-- De nachtelijke upload van auto's liep tegen de 8 seconden van de API-rol aan. Alleen de serversleutel
-- (GitHub Actions) krijgt meer tijd; bezoekers van de site houden hun korte limiet.
alter role service_role set statement_timeout = '60s';
notify pgrst, 'reload config';
