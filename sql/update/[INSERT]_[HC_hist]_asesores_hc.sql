;WITH CTE AS (
	SELECT 
        TRIM(u.nombres) AS nombtrim,
        u.Usuario,
		ROW_NUMBER() OVER(
			PARTITION BY TRIM(u.nombres)
			ORDER BY TRY_CAST(g.Fecha AS date) DESC
		) AS rn
	FROM Reportes_Excel_Cobranza.dbo.users u WITH (NOLOCK)
	INNER JOIN bcp.dbo.gestion g WITH (NOLOCK)
		ON g.IdUsuario = u.IdUsuario
	WHERE TipoUsuario = 'Asesor'
		AND Usuario NOT LIKE '%DEMO'
)
SELECT nombtrim, Usuario
FROM CTE
WHERE rn = 1