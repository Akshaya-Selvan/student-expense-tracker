
import importlib.util
from pathlib import Path

file_path = Path(__file__).with_name("code.py")

spec = importlib.util.spec_from_file_location(
    "expense_app", file_path
)

app_module = importlib.util.module_from_spec(spec)

project_folder = Path(__file__).parent

app_module.app.template_folder = str(project_folder / "templates")
app_module.app.static_folder = str(project_folder / "static")

spec.loader.exec_module(app_module)

def setup_test_app(tmp_path):
    app_module.DB = str(tmp_path / "test.db")
    app_module.setup()
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def test_home_page(tmp_path):
    client = setup_test_app(tmp_path)
    response = client.get("/")
    assert response.status_code == 200


def test_add_expense(tmp_path):
    client = setup_test_app(tmp_path)

    response = client.post("/add", data={
        "amount": "100",
        "description": "Lunch",
        "category": "1",
        "date": "2026-11-30"
    })

    assert response.status_code == 302

    response = client.get("/")
    assert b"Lunch" in response.data
