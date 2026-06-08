SELECT 
    anexo,
    campana,
    canal,
    cartera,
    causa,
    corta,
    dia,
    disposition,
    documento,
    duration,
    estado,
    gestion,
    idcliente,
    mes,
    obs,
    start,
    subcartera,
    supervisor,
    telefono
FROM resultados_listas
WHERE start ~ '^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'
    AND (start::timestamp)::date >= date_trunc('month', CURRENT_DATE)::date