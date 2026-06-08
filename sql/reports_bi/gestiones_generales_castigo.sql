--EXEC sgbpo.dbo.sp_Procesar_Reporte_Gestiones_Generales

SELECT *
FROM sgbpo.banco.gestiones_generales
WHERE codmes = :codmes;