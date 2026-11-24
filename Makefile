# Atajos de desarrollo local. CI no los usa (ver .gitlab-ci.yml).
# Los tests del backend leen TEST_DATABASE_URL del .env de la raíz
# (tests/conftest.py); no hace falta exportarlo.

.PHONY: test test-files lint contract check

# Suite completa del backend en paralelo, una base de datos por worker.
test:
	cd backend && uv run --locked pytest -q -n 8

# Solo los tests de la tarea en curso: make test-files FILES="tests/test_x.py tests/test_y.py"
test-files:
	cd backend && uv run --locked pytest -q $(FILES)

lint:
	cd backend && uv run --locked ruff check --no-cache . && uv run --locked ruff format --no-cache --check .

# Contrato: exporta /openapi.json igual que el job contract-export, regenera
# types.gen.ts y pasa los tests del contrato del frontend.
contract:
	cd backend && uv run --locked python -c 'import json; from app.main import app; open("../frontend/openapi/openapi.json", "w", encoding="utf-8").write(json.dumps(app.openapi(), indent=2, ensure_ascii=False))'
	cd frontend && npm run --silent generate:api && npx vitest run src/lib/api

# Lo que tiene que estar en verde antes de cada commit.
check: lint test contract
