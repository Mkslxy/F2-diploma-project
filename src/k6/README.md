# k6 Load & Race-Condition Verification Suite

Скрипти верифікують вимоги `SRS-NFR-PERF-01..03` та захист від Double-Booking (`ADR-001`).
За замовчуванням запити спрямовано на порт `8000` (Backend Core API через PgBouncer), щоб одно-IP-навантажувальний генератор не спрацьовував обмежувач Rate Limiting на Nginx (`100 req/min` на IP).

1. **Читання розкладу 300 RPS (`p95 <= 120 ms`):**
   ```bash
   k6 run src/k6/schedule_read_spike.js
   ```
2. **Конкурентний стрес-тест 100 запитів на 1 слот (`p95 <= 250 ms`, рівно 1 бронь / 99 конфліктів `409`):**
   ```bash
   k6 run src/k6/concurrent_booking_stress.js
   ```
3. **Видача агрегованої аналітики з кешу Redis (`p95 <= 50 ms`):**
   ```bash
   k6 run src/k6/analytics_cache_bench.js
   ```
