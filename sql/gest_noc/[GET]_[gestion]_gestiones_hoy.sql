SELECT DISTINCT
    g.documento,
    g.Fecha,
    g.Hora AS hora,
    u.nombres AS nombre,
    g.agente_registro AS usuario,
    g.IdCliente,
    g.IdGestion,
    g.IdUsuario,
    s.supervisor AS EQUIPO,
    COALESCE(g.CodIndicador, cd.CodIndicador) AS CodIndicador,
    tp.contacto AS tipocontacto,
    g.Gestion,
    g.telefono,
    CAST(RIGHT(g.Fecha, 2) AS INT) AS dia,
    CAST(LEFT(g.Hora, 2) AS INT) AS hor,
    s.jefatura,
    s.supervisor
FROM bcp.dbo.gestion g 
INNER JOIN bcp.dbo.tipificacion_peso tp
    ON tp.idtipificacion = g.IdIndicador
INNER JOIN Reportes_Excel_Cobranza.dbo.users u
    ON u.IdUsuario = g.IdUsuario
LEFT JOIN sgbpo.dbo.HC_hist s
    ON s.usuario_ucm = u.Usuario
    AND s.fecha_hc = :fecha
LEFT JOIN bcp.dbo.codindicadornew cd
	ON cd.IdIndicador = g.IdIndicador
WHERE g.Fecha = :fecha
    AND u.nombres NOT IN (
        SELECT nombre FROM usuarios_excluidos_gestiones
    );