    SELECT 
		COALESCE(g.CodIndicador, cd.CodIndicador) AS CodIndicador,
		g.Fecha,
		g.Gestion,
		g.Hora,
		g.IdCliente,
		g.IdGestion,
		g.IdIndicador,
		g.IdUsuario,
		g.TipoTel,
		g.agente_registro,
		g.anexo,
		g.documento,
		g.id_cartera,
		g.label_cartera,
		g.nombres,
		g.respast,
		g.telefono,
        tp.contacto AS CodTipoContacto,
        --tp.CodTipoContacto,
        ROW_NUMBER() OVER (
            PARTITION BY u.Usuario 
            ORDER BY g.Fecha DESC
        ) AS rn
    FROM bcp.dbo.gestion g
    INNER JOIN (
        SELECT IDC, ESTADO_RETIRO
        FROM bcp.fuente.asignacion_gestion_resultado
        WHERE ESTADO_RETIRO = 'ACTIVO'
    ) a ON a.IDC = g.documento
    INNER JOIN bcp.dbo.tipificacion_peso tp
        ON tp.idtipificacion = g.IdIndicador
    INNER JOIN Reportes_Excel_Cobranza.dbo.users u
        ON u.IdUsuario = g.IdUsuario
        AND u.TipoUsuario = 'Asesor'
        AND u.Usuario NOT LIKE '%DEMO'
    LEFT JOIN bcp.dbo.codindicadornew cd
	    ON cd.IdIndicador = g.IdIndicador
    WHERE g.Fecha >= :fecha_inicio
        AND tp.contacto = 'CEF'
        AND COALESCE(g.CodIndicador, cd.CodIndicador) IN ('ACT', 'NOC', 'TAT')
        AND g.agente_registro IN (
            SELECT usuario FROM usuarios_cef
        )
