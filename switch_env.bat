@echo off
REM ============================================================
REM  switch_env.bat — Chuyển đổi nhanh giữa local và docker env
REM  Usage:
REM    switch_env.bat local    → Copy .env.local → .env
REM    switch_env.bat docker   → Copy .env.docker → .env
REM ============================================================

if "%1"=="" (
    echo Usage: switch_env.bat [local^|docker]
    echo   local  — Chay bang python run_all.py, Kafka/Debezium Docker exposed ports
    echo   docker — Chay bang docker-compose up, internal Docker network
    exit /b 1
)

if /i "%1"=="local" (
    copy /Y .env.local .env
    echo [OK] Switched to LOCAL environment
    echo     - Django services: python run_all.py
    echo     - Infra containers: docker compose up -d postgres mysql neo4j kafka debezium kafka-ui
    echo     - PG:              Docker port 5433
    echo     - Kafka:           localhost:9094
    echo     - Debezium:        localhost:8083
    exit /b 0
)

if /i "%1"=="docker" (
    copy /Y .env.docker .env
    echo [OK] Switched to DOCKER environment
    echo     - All services:    docker compose up -d
    echo     - PG:              postgres:5432 (internal)
    echo     - Kafka:           kafka:9092 (internal)
    echo     - Debezium:        debezium:8083 (internal)
    exit /b 0
)

echo [ERROR] Unknown environment: %1
echo Usage: switch_env.bat [local^|docker]
exit /b 1
