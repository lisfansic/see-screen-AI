.PHONY: up down build logs test clean models clean-db reset

up: models
	@xhost +local: >/dev/null 2>&1 || true
	docker compose up --build
	@echo "see-screen-AI started at http://localhost:8000"

down:
	-docker compose down --remove-orphans

restart: down up

build:
	docker compose build --no-cache

logs:
	docker compose logs -f --tail=50

test:
	DATA_DIR= unset DATA_DIR && python3 -m pytest tests/ -q --tb=short

models:
	@bash scripts/download_models.sh

# 清除所有数据（数据库 + 截图），完全重置项目，不可恢复
clean-db:
	@echo "⚠ 删除所有数据（数据库 + 截图）..."
	-docker compose down --remove-orphans
	-docker volume rm see-screen-ai_shared_data
	@rm -rf data/screenshots/ 2>/dev/null || true
	@rm -f see-screen.db cache.db 2>/dev/null || true
	@echo "✓ 数据已清除，正在重启服务..."
	@$(MAKE) up

# 别名
reset: clean-db

shell-capture:
	docker compose exec capture bash

shell-memory:
	docker compose exec memory bash

shell-web:
	docker compose exec web bash

ps:
	docker compose ps
