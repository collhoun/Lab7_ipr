# Краткая инструкция по воспроизведению Lab7

## TL;DR - За 5 минут

```bash
cd c:\Users\Huawei\ИПР_Лабы\Lab7
docker build -t my-calculator:v1 .
docker-compose up -d

# 4. Откройте в браузере
# - Приложение: http://localhost:8080
# - Prometheus: http://localhost:9090
# - Grafana: http://localhost:3000 (admin/admin)
# - Tempo: http://localhost:3200

# 5. Сгенерируйте трафик
# Введите несколько выражений в приложение на http://localhost:8080

# 6. Проверьте результаты
# - Targets в Prometheus: http://localhost:9090/targets ✅ должно быть UP
# - Dashboard в Grafana: http://localhost:3000 ✅ должны быть метрики
# - Traces в Tempo: Grafana → Explore → Tempo ✅ должны быть traces

# 7. Сделайте скриншоты и сохраните в docs/screenshots/lab7/
```

## Проверочный список

После выполнения инструкции вы должны увидеть:

- [ ] **Prometheus**: Job "calculator" в статусе **UP**
  - Откройте http://localhost:9090/targets
  - Ищите строку "calculator" с зеленым "UP"

- [ ] **Grafana Dashboard**: метрики калькулятора
  - Откройте http://localhost:3000 → выберите Dashboard
  - Должны быть видны панели с метриками

- [ ] **Tempo Traces**: распределенные traces запросов
  - Откройте http://localhost:3000 → Explore → Tempo
  - Найдите traces по HTTP запросам


## Компоненты стека

| Компонент | Порт | URL | Описание |
|-----------|------|-----|---------|
| Calculator | 8080 | http://localhost:8080 | Flask приложение |
| Prometheus | 9090 | http://localhost:9090 | Сбор метрик |
| Grafana | 3000 | http://localhost:3000 | Визуализация (admin/admin) |
| Tempo | 3200 | http://localhost:3200 | OTLP traces |

## Метрики приложения

### HTTP Метрики
- `http_requests_total` - счетчик запросов
- `http_request_duration_seconds` - гистограмма задержек

### Бизнес-метрики
- `calculations_total` - счетчик вычислений
- `calculation_errors_total` - счетчик ошибок
- `active_calculations` - активные операции

## Остановка

```bash
docker-compose down
```

