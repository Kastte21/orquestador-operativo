;WITH UsuariosUnicos AS (
    SELECT 
        Usuario, 
        IdUsuario,
        ROW_NUMBER() OVER(PARTITION BY Usuario ORDER BY IdUsuario DESC) as rn
    FROM Reportes_Excel_Cobranza.dbo.users WITH (NOLOCK)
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
    COALESCE(gest.IdUsuario, u.IdUsuario) AS IdUsuario,
    gest.totalGest
FROM sgbpo.dbo.HC_hist hc
LEFT JOIN UsuariosUnicos u
    ON u.Usuario = hc.usuario_ucm 
    AND u.rn = 1
LEFT JOIN Gestiones gest 
    ON gest.IdUsuario = u.IdUsuario
WHERE hc.fecha_hc = :fecha
	AND hc.estado_asesor = 'ACTIVO'