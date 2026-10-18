import pathlib


def test_compose_wrapper_accepts_discovered_layouts_not_fixed_opt_app():
    wrapper = pathlib.Path("app/assets/controlcenter-compose").read_text()
    assert "/opt/*/compose.yml" not in wrapper
    assert "com.docker.compose.project.config_files" in wrapper
    assert "docker-compose.yml" in wrapper
    assert "Compose path is not associated with a discovered Docker Compose project" in wrapper


def test_compose_file_editor_uses_docker_discovery_allowlist():
    wrapper = pathlib.Path("app/assets/controlcenter-compose-file").read_text()
    assert "/opt/<app>/compose.yml" not in wrapper
    assert "com.docker.compose.project.config_files" in wrapper
    assert '"docker-compose.yml"' in wrapper
    assert "discovered_compose_files" in wrapper


def test_compose_wrapper_allows_pcc_managed_project_before_first_up():
    wrapper = pathlib.Path("app/assets/controlcenter-compose").read_text()
    assert '.pcc-managed' in wrapper
    assert 'project_dir=${resolved%/*}' in wrapper
    assert 'return 0' in wrapper
