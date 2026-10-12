import re
import httpx

GITHUB_SEARCH = "https://api.github.com/search/issues"
MAX_RESULTS = 10


def _version_text(value):
    if not value:
        return None
    return str(value).strip().lstrip("v")


def _contains_version(text, version):
    if not text or not version:
        return False

    pattern = (
        r"(?<![\d.])v?"
        + re.escape(version)
        + r"(?![\d.])"
    )

    return bool(re.search(pattern, text, re.IGNORECASE))


def _classify(issue, installed, targets):
    title = issue.get("title") or ""
    body = issue.get("body") or ""

    installed = _version_text(installed)
    targets = [_version_text(v) for v in targets]

    source_in_title = _contains_version(title, installed)

    targets_in_title = [
        version for version in targets
        if _contains_version(title, version)
    ]

    source_in_body = _contains_version(body, installed)

    targets_in_body = [
        version for version in targets
        if _contains_version(body, version)
    ]

    upgrade_words = (
        "update",
        "upgrade",
        "updating",
        "upgrading",
        "migration",
        "migrate"
    )

    title_lower = title.lower()
    body_lower = body.lower()

    title_upgrade_context = any(
        word in title_lower
        for word in upgrade_words
    )

    body_upgrade_context = any(
        word in body_lower
        for word in upgrade_words
    )

    # Màxima confiança:
    # origen + destí + context d'upgrade explícits al títol.
    if (
        source_in_title
        and targets_in_title
        and title_upgrade_context
    ):
        return "exact_upgrade_match", 100

    # Candidat fort:
    # el títol parla explícitament d'upgrade i conté
    # almenys una versió implicada; el body confirma l'altra.
    title_has_version = (
        source_in_title
        or bool(targets_in_title)
    )

    body_completes_path = (
        (source_in_title and bool(targets_in_body))
        or (targets_in_title and source_in_body)
    )

    if (
        title_upgrade_context
        and title_has_version
        and body_completes_path
    ):
        return "upgrade_related", 80

    # Informació útil per diagnòstic, però NO és un
    # Known Upgrade Issue del nostre camí.
    if (
        body_upgrade_context
        and (
            source_in_body
            or bool(targets_in_body)
        )
    ):
        return "version_mention", 20

    return "noise", 0


async def _search(query):
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(10.0),
        follow_redirects=True
    ) as client:
        response = await client.get(
            GITHUB_SEARCH,
            params={
                "q": query,
                "sort": "created",
                "order": "desc",
                "per_page": MAX_RESULTS
            },
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "URIester-Control-Center"
            }
        )

        response.raise_for_status()
        return response.json()


async def find_known_issues(installed, path):
    installed_text = _version_text(installed)

    targets = [
        _version_text(item.get("version"))
        for item in path
        if item.get("version")
    ]

    if not installed_text or not targets:
        return []

    latest = targets[-1]
    first_target = targets[0]

    queries = [
        (
            f'repo:immich-app/immich is:issue '
            f'"{installed_text}" "{latest}"'
        )
    ]

    if first_target != latest:
        queries.append(
            f'repo:immich-app/immich is:issue '
            f'"{installed_text}" "{first_target}"'
        )

    found = {}

    for query in queries:
        try:
            data = await _search(query)
        except Exception:
            continue

        for issue in data.get("items", []):
            if "pull_request" in issue:
                continue

            number = issue.get("number")
            if number is None:
                continue

            relevance, score = _classify(
                issue,
                installed_text,
                targets
            )

            if score < 70:
                continue

            found[number] = {
                "number": number,
                "title": issue.get("title"),
                "state": issue.get("state"),
                "created_at": issue.get("created_at"),
                "updated_at": issue.get("updated_at"),
                "url": issue.get("html_url"),
                "authority": "upstream_issue",
                "repository": "immich-app/immich",
                "severity": (
                    "warning"
                    if issue.get("state") == "open"
                    else "review"
                ),
                "relevance": relevance,
                "score": score,
                "blocks_upgrade": False
            }

    return sorted(
        found.values(),
        key=lambda issue: (
            issue["score"],
            issue.get("created_at") or ""
        ),
        reverse=True
    )
