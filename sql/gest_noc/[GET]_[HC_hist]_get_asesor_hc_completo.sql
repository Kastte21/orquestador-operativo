WITH UsuariosUnicos AS (
    SELECT 
        u.Usuario, 
        u.IdUsuario,
        ROW_NUMBER() OVER(
            PARTITION BY TRIM(u.Usuario)
            ORDER BY TRY_CAST(g.Fecha AS date) DESC
        ) AS rn
    FROM Reportes_Excel_Cobranza.dbo.users u WITH (NOLOCK)
    INNER JOIN (
        SELECT IdUsuario, MAX(Fecha) AS Fecha
        FROM bcp.dbo.gestion WITH (NOLOCK)
        GROUP BY IdUsuario
    ) g ON g.IdUsuario = u.IdUsuario
    WHERE TipoUsuario = 'Asesor'
      AND Usuario NOT LIKE '%DEMO'
),
HcUnicos AS (
    SELECT 
        *,
        ROW_NUMBER() OVER(
            PARTITION BY usuario_ucm 
            ORDER BY fecha_hc DESC
        ) AS rn
    FROM sgbpo.dbo.HC_hist WITH (NOLOCK)
),
Gestiones AS (
    SELECT
        g.IdUsuario,
        COUNT(*) AS totalGest
    FROM bcp.dbo.gestion g WITH (NOLOCK)
    WHERE TRY_CAST(g.Fecha AS date) = :fecha
    GROUP BY g.IdUsuario
)
SELECT  
    hc.*,
    COALESCE(gest.IdUsuario, u.IdUsuario, uf.IdUsuario) AS IdUsuario,
    gest.totalGest AS totalGest
FROM HcUnicos hc
LEFT JOIN UsuariosUnicos u
    ON u.Usuario = hc.usuario_ucm AND u.rn = 1
LEFT JOIN Gestiones gest
    ON gest.IdUsuario = u.IdUsuario
OUTER APPLY (
    -- Fallback: si no hay gestiones ni fila en UsuariosUnicos,
    -- toma el IdUsuario directo de users
    SELECT TOP 1 us.IdUsuario
    FROM Reportes_Excel_Cobranza.dbo.users us WITH (NOLOCK)
    WHERE us.Usuario = hc.usuario_ucm
) uf
WHERE hc.rn = 1;