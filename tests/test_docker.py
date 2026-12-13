"""Docker dosyalarının statik kontrolleri: Docker gerektirmez, CI'da da çalışır.

Konteynerlerin gerçekten çalıştığı burada değil, elle `docker compose up` ile denenir;
bu testler sessizce bozulabilecek bağlantıları yakalar (model adı, gizli dosyalar, portlar).
"""

from __future__ import annotations

from pathlib import Path

import yaml

from src import rag

KOK = Path(__file__).resolve().parent.parent
DOCKERFILE = (KOK / "Dockerfile").read_text(encoding="utf-8")
COMPOSE = yaml.safe_load((KOK / "docker-compose.yml").read_text(encoding="utf-8"))
SERVISLER = COMPOSE["services"]


def test_image_bakes_the_same_embedding_model_the_code_uses():
    # Farklı olursa konteyner modeli bulamaz (HF_HUB_OFFLINE=1) ve arama çalışmaz.
    assert f"'{rag.MODEL_ADI}'" in DOCKERFILE
    assert "HF_HUB_OFFLINE=1" in DOCKERFILE


def test_image_runs_as_non_root_user():
    assert "\nUSER " in DOCKERFILE


def test_secrets_and_local_data_stay_out_of_image():
    girmeyenler = (KOK / ".dockerignore").read_text(encoding="utf-8").split()
    for yol in (".env", ".venv/", ".git/", "data/"):
        assert yol in girmeyenler


def test_ports_are_only_open_to_this_computer():
    for ad, servis in SERVISLER.items():
        for port in servis.get("ports", []):
            assert port.startswith("127.0.0.1:"), f"{ad}: {port} ağa açık"
    assert "ports" not in SERVISLER["db"]  # veritabanı dışarıya hiç açılmıyor


def test_app_containers_reach_db_by_service_name():
    for ad in ("api", "veri"):
        assert "@db:5432/faiz_karar_destek" in SERVISLER[ad]["environment"]["DATABASE_URL"]
    assert SERVISLER["panel"]["environment"]["API_URL"] == "http://api:8000"


def test_db_init_scripts_exist_and_run_in_order():
    initler = sorted(
        v.split(":")[1] for v in SERVISLER["db"]["volumes"] if "docker-entrypoint-initdb.d" in v
    )
    assert [Path(i).name for i in initler] == ["01_schema.sql", "02_rag_schema.sql"]
    for v in SERVISLER["db"]["volumes"]:
        if v.startswith("./"):
            assert (KOK / v.split(":")[0]).exists(), v


def test_data_pipeline_runs_only_when_asked():
    assert SERVISLER["veri"]["profiles"] == ["veri"]
    komut = " ".join(SERVISLER["veri"]["command"])
    assert komut.index("src.pipeline") < komut.index("src.ppk_fetch") < komut.index("src.ppk_index")
