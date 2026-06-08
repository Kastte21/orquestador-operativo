python main.py -noc                                    # NOC con fecha de hoy
python main.py -noc --fecha 2026-03-05              # NOC con fecha específica
python main.py -noc --no-presentes                     # NOC con no presentes

python main.py -noc --no-presentes --manual  --fecha 2026-05-18        # NOC con no presentes manual

python main.py -noc --no-presentes --modo distribucion # NOC con opciones
python main.py --cef                                    # CEF
python main.py --cef --fecha-inicio 2026-03-01
python main.py -i                                       # Reportes inicio del día
python main.py -i --fecha "2026-03-05"                 # Reportes inicio del día para fecha
python main.py -f                                       # Reportes fin del día
python main.py -f --fecha "2026-03-05"                 # Reportes fin del día para fecha
python main.py -c                                       # Actualización de campañas
python main.py -c --codmes_camp 202603                  # Campañas con mes específico
python main.py -u                                       # Cargar HC desde Excel
python main.py -u --hc_file "data/raw/HC.xlsx"         # HC con archivo específico
python main.py -u --hc_dir "data/raw/"                 # HC con carpeta específica
python main.py -u --hc_debug                            # HC con diagnóstico
python main.py -est                                     # Cargar estrategia
python main.py --carga-virtuales                        # Cargar virtuales

python main.py --carga-virtuales --skip-delete          # Virtuales sin delete

python main.py --carga-canales                          # Cargar canales alternos
python main.py --carga-ivr                              # Cargar IVR
python main.py --carga-masiva                           # Carga masiva (3 carpetas)
python main.py --carga-pagos-bcp                        # Cargar pagos BCP
python main.py --carga-pagos-bcp --pagos-bcp-file "ruta.xlsx" # Pagos BCP con archivo
python main.py --carga-pagos-bcp --pagos-bcp-dir "ruta" # Pagos BCP con carpeta
python main.py --info-adicional                         # Info adicional
python main.py --info-search                            # Search
python main.py --info-search --codmes 202605
python main.py --inhibiciones                           # Inhibiciones (ReporteInhibiciones_*.xlsx + BlackList_*.csv)

python main.py -e --modo-enriq inicio
python main.py -e --modo-enriq semanal

python main.py --migrar-resultados-listas

python main.py --carga-campania                         # Codmes actual
python main.py --carga-campania --codmes 202606         # Codmes especifico
python main.py --carga-meta                             # Toma el perido actual
python main.py --carga-meta --codmes 202605             # toma el codmes especifico
