SELECT DISTINCT
	CASE
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%EDWARD%' THEN 'EDWARD VILLANUEVA'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%EYMIE%' THEN 'EYMIE BEGAZO'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%MARIA%' THEN 'MARIA JOSE MANSILLA'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%FABIOLA%' THEN 'FABIOLA ROJAS'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%SOFIA%' THEN 'SOFIA PEÑA'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%KARLA%' THEN 'KARLA MONTESINOS'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%BARBARA%' THEN 'BARBARA MEJIAS'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%ARTURO Y CAMILA%' THEN 'ARTURO Y CAMILA'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%ARTURO%' THEN 'ARTURO Y CAMILA'--'ARTURO ARCE'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%CAMILA%' THEN 'ARTURO Y CAMILA'--'CAMILA ROSADO'
		ELSE 'SIN SUPER'
	END AS supervisor,
	a.Fecha,a.Gestion,
	a.telefono,
	b.contacto AS tipocontacto,
	a.documento,
	e.cliente,
	TipoTel,
	CASE 
		WHEN LEN(a.telefono) = 9 THEN 'CELULAR'
		ELSE 'TELE.FIJO' 
	END tipooperador,
	e.subcartera,
	COALESCE(hc.dni, d.dni) AS dni,
	COALESCE(c.nombres, hc.nombre) AS nombres,
	a.respast,
	a.IdIndicador,
	COALESCE(a.CodIndicador, cd.CodIndicador) AS CodIndicador,
	CASE
		WHEN f.idgestion IS NULL THEN 0 
		ELSE 1 
	END tasacierre,
	CASE 
		WHEN t.idcompromiso IS NULL THEN 0 
		ELSE 1
	END qpago,
	CASE 
		WHEN f.idgestion IS NULL THEN 0 
		ELSE 1
	END qpdp,
	a.Hora
FROM bcp.dbo.gestion a WITH(NOLOCK)
INNER JOIN bcp.dbo.tipificacion_peso b
	ON a.IdIndicador = b.idtipificacion
INNER JOIN Reportes_Excel_Cobranza.dbo.users c
	ON c.IdUsuario = a.IdUsuario
LEFT JOIN bcp.dbo.codindicadornew cd
	ON cd.IdIndicador = a.IdIndicador
LEFT JOIN Reportes_Excel_Cobranza.dbo.HC_ASESOR d 
	ON d.idusuario=c.IdUsuario
LEFT JOIN sgbpo.dbo.HC_hist hc
	ON hc.usuario_ucm = c.Usuario
	AND hc.fecha_hc = :fecha
INNER JOIN (SELECT IDC as dni, CARTERA AS subcartera, NOMBRE_TITULAR AS cliente FROM bcp.fuente.asignacion) e
	ON e.dni = a.documento
LEFT JOIN bcp.dbo.compromiso f
	ON f.IdGestion = a.IdGestion
LEFT JOIN bcp.dbo.pago t 
	ON f.IdCompromiso=t.idcompromiso
WHERE CONVERT(DATE, a.fecha) = :fecha

-- =====================================================
-- GESTIONES VIRTUALES
-- =====================================================
UNION ALL
SELECT DISTINCT  
	CASE
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%EDWARD%' THEN 'EDWARD VILLANUEVA'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%EYMIE%' THEN 'EYMIE BEGAZO'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%MARIA%' THEN 'MARIA JOSE MANSILLA'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%FABIOLA%' THEN 'FABIOLA ROJAS'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%SOFIA%' THEN 'SOFIA PEÑA'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%KARLA%' THEN 'KARLA MONTESINOS'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%BARBARA%' THEN 'BARBARA MEJIAS'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%ARTURO Y CAMILA%' THEN 'ARTURO Y CAMILA'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%ARTURO%' THEN 'ARTURO Y CAMILA'--'ARTURO ARCE'
		WHEN COALESCE(hc.supervisor, d.supervisor) LIKE '%CAMILA%' THEN 'ARTURO Y CAMILA'--'CAMILA ROSADO'
		ELSE 'SIN SUPER'
	END AS supervisor,
	a.Fecha,a.Gestion,
	a.telefono,
	b.contacto AS tipocontacto,
	a.documento,
	e.cliente,
	a.TipoTel,
	CASE
		WHEN LEN(a.telefono) = 9 THEN 'CELULAR' 
		ELSE 'TELE.FIJO' 
	END tipooperador,
	e.subcartera,
	COALESCE(hc.dni, d.dni) AS dni,
	COALESCE(c.nombres, hc.nombre) AS nombres,
	a.respast,
	a.IdIndicador,
	COALESCE(a.CodIndicador, cd.CodIndicador) AS CodIndicador,
	CASE 
		WHEN f.idgestion IS NULL THEN 0 
		ELSE 1 
	END tasacierre,
	CASE
		WHEN t.idcompromiso IS NULL THEN 0 
		ELSE 1
	END qpago,
	CASE
		WHEN f.idgestion IS NULL THEN 0 
		ELSE 1
	END qpdp,
	a.Hora
FROM Reportes_Excel_Cobranza.dbo.management_virtuales a WITH(NOLOCK)  
INNER JOIN bcp.dbo.tipificacion_peso b 
	ON a.IdIndicador=b.idtipificacion
INNER JOIN Reportes_Excel_Cobranza.dbo.users c 
	ON c.IdUsuario=a.IdUsuario
LEFT JOIN bcp.dbo.codindicadornew cd
	ON cd.IdIndicador = a.IdIndicador
LEFT JOIN Reportes_Excel_Cobranza.dbo.HC_ASESOR d 
	ON d.idusuario=c.IdUsuario
LEFT JOIN sgbpo.dbo.HC_hist hc
	ON hc.usuario_ucm = c.Usuario
	AND hc.fecha_hc = :fecha
INNER JOIN (SELECT IDC as dni, CARTERA AS subcartera, NOMBRE_TITULAR AS cliente FROM bcp.fuente.asignacion) e
	ON e.dni=a.documento
LEFT JOIN bcp.dbo.compromiso f
	ON f.IdGestion = a.IdGestion
LEFT JOIN bcp.dbo.pago t 
	ON f.IdCompromiso=t.idcompromiso
WHERE CONVERT(DATE, a.fecha)= :fecha