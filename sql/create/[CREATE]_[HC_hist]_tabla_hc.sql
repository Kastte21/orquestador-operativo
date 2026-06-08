DROP TABLE IF EXISTS sgbpo.dbo.HC_hist;
CREATE TABLE sgbpo.dbo.HC_hist (
    nombre_archivo varchar(50),
    fecha_hc date,
    fecha_ingreso date,
    estado_asesor varchar(10),
    gestion varchar(20),
    jefatura varchar(50),
    supervisor varchar(50),
    tipo_gestor varchar(20),
    dni varchar(20),
    nombre varchar(150),
    nombre_ant varchar(150),
    usuario_ucm varchar(50)
);

ALTER TABLE sgbpo.dbo.HC_hist
ADD row_hash AS CONVERT(varbinary(32), HASHBYTES(
    'SHA2_256',
    CONCAT(
        ISNULL(nombre_archivo,''),'|',
        ISNULL(CONVERT(varchar(10), fecha_hc, 120),''),'|',
        ISNULL(CONVERT(varchar(10), fecha_ingreso, 120),''),'|',
        ISNULL(estado_asesor,''),'|',
        ISNULL(gestion,''),'|',
        ISNULL(jefatura,''),'|',
        ISNULL(supervisor,''),'|',
        ISNULL(tipo_gestor,''),'|',
        ISNULL(dni,''),'|',
        ISNULL(nombre,''),'|',
        ISNULL(nombre_ant,''),'|',
        ISNULL(usuario_ucm,'')
    )
)) PERSISTED;

CREATE UNIQUE NONCLUSTERED INDEX UX_HC_hist_row_hash
ON sgbpo.dbo.HC_hist(row_hash)
WITH (IGNORE_DUP_KEY = ON);


/*
DELETE FROM sgbpo.dbo.HC_hist 
WHERE usuario_ucm = 'AWAYALA' 
    AND jefatura = 'DIANA ARIAS' 
    AND supervisor = 'JOSUE RIOS' 
    AND fecha_hc = '2026-01-20';
*/