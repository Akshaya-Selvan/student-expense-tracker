
import importlib.util
from pathlib import Path

project_folder = Path(__file__).parent

# Find the folder containing index.html
index_files = list(project_folder.rglob("index.html"))

if not index_files:
    raise FileNotFoundError("index.html was not found in the project")

template_folder = index_files[0].parent

# Find the main Python file
code_file = project_folder / "code.py"

spec = importlib.util.spec_from_file_location(
    "expense_app", code_file
)

app_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_module)

# Set the correct Flask template location
app_module.app.template_folder = str(template_folder)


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

    assert response.status_code == 200
    assert b"Lunch" in response.data
