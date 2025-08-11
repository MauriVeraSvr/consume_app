import pandas as pd
import plotly.express as px
from dash import Dash, dcc, html, Input, Output, State
import base64
from plotly.subplots import make_subplots
import plotly.graph_objects as go
from functions import * 

data_dict = {}
fabricantes_set = set([])
freq_options = [
    {'label': 'Segundos', 'value': 's'},
    {'label': 'Minutos', 'value': 'min'},
    {'label': 'Quartiles', 'value': 'Q'},
    {'label': 'Horas', 'value': 'h'},
    {'label': 'Días', 'value': 'D'},
    {'label': 'Semanas', 'value': 'W'},
    {'label': 'Meses', 'value': 'ME'},
    {'label': 'Años', 'value': 'YE'}
]

# App de Dash

app = Dash(__name__, external_stylesheets=[
     "https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css"
])
server = app.server

app.layout = html.Div([
    html.H2("Dashboard de Potencia y Consumo"),
    html.Div([
        dcc.Upload(
            id='upload-data',
            children=html.Button("📁 Cargar archivo CSV", className="btn btn-primary"),
            multiple=False,
            accept=".csv",
        ),
        dcc.Checklist(  # o dcc.RadioItems si prefieres selección única
            id='fabricante-radio',
            options=[], 
            value=[],
            inline=True,
            #inputStyle={'marginRight': '6px', 'marginLeft': '6px'},
            className='d-flex justify-content-between mx-2'
        ),
        #html.Div(id='nombre-archivo-container', className='d-none'),
    ], className='d-flex justify-content-between'),

    html.Div([
        dcc.RadioItems(
            id='radio-frecuencia',  
            options=freq_options,
            value=None,
            #inputStyle={'marginRight': '6px', 'marginLeft': '6px'},
            className='d-flex justify-content-between mx-2'
        ),
        dcc.Checklist(
            id='potencias-checklist',
            options=[
                {'label': 'Potencia Total', 'value': 0},
                {'label': 'Potencia Fase A', 'value': 1},
                {'label': 'Potencia Fase B', 'value': 2},
                {'label': 'Potencia Fase C', 'value': 3},
            ],
            value=list(range(0,4)),
            inline=True,
            #inputStyle={'marginRight': '6px', 'marginLeft': '20px'},
            className='d-flex justify-content-start mx-2'
        )

    ], id='radio-frecuencia-container', className='d-none'),

    html.Div([
        dcc.Graph(
            id='grafico',
            config = {
                'displaylogo': False,
                'modeBarButtonsToRemove': ['zoomIn', 'zoomOut'],
                'toImageButtonOptions': { 'height': 700, 'width': 500, }
            }   
        )

    ], id='grafico-container', style={'height': '70vh', 'width': '100%'}, className='d-none')
], className="container-fluid  mt-4 mx-1")
        

@app.callback(
    Output('radio-frecuencia', 'value'),
    Output('radio-frecuencia-container', 'className'),
    Output('fabricante-radio', 'options'),
    

    Input('upload-data', 'contents'),
    State('upload-data', 'filename'),
    State('radio-frecuencia', 'value'),
    State('fabricante-radio', 'value'),

)

def cargar_df(contents, filename, value, fab_values):
    global data_dict, fabricantes_set
    freq = value if value is not None else "min"
    if contents is None:
        return None, 'd-none', [],
    # Separar tipo de contenido y datos codificados
    _, content_string = contents.split(',')

    # Decodificar y leer con pandas
    decoded = base64.b64decode(content_string)

    try:
        primeras_lineas = decoded.decode('utf-8').split('\n')[:2]
        if any("Time Bucket (Europe/Budapest)" in linea for linea in primeras_lineas):
            fabricante = "Emporia"
        elif any("P medio L1" in linea for linea in primeras_lineas):
            fabricante = "RaconT"
        elif any("CUPS" in linea for linea in primeras_lineas):
            fabricante = "E-Redes"
        elif any("Temp (C)" in linea for linea in primeras_lineas):
            fabricante = "Current cost"
        else:
            print("No existe el fabricante para este tipo de datos.")
            return None, 'd-none', []
        
        fabricantes_set.add(fabricante) # Se añade al conjunto para evitar duplicados.
        # Cargamos los datos.
        if fabricante == "Emporia":
            data_dict[fabricante] = load_data_emporia(decoded)
        elif fabricante == "RaconT":
            data_dict[fabricante] = load_data_raconT(decoded)
        elif fabricante == "E-Redes":
            data_dict[fabricante] = load_data_eredes(decoded)
        else:
            data_dict[fabricante] = load_data_current_cost(decoded)
        
        options = [{'label': fab, 'value': fab} for fab  in fabricantes_set]
        # Devolver datos y opciones.
        if "E-Redes" in fab_values or fabricante == "E-Redes":
            freq = 'Q' if value in ['s', 'min'] else value
        else:
            freq = 'min'
        
        return freq ,'', options
    

    except Exception as e:
        print("Error al cargar archivo:", e)
        options = [{'label': fab, 'value': fab} for fab  in fabricantes_set]
        return None, 'd-none', options

    

@app.callback(
    Output('grafico', 'figure'),
    Output('grafico-container', 'className'),  
    Output('radio-frecuencia', 'options'), 
    
    Input('radio-frecuencia', 'value'),
    Input('fabricante-radio', 'value'),
    Input('potencias-checklist', 'value')
)

def actualizar_grafico(frecuencia, fabricantes, potencias):
    global data_dict, freq_options

    if len(fabricantes) == 0 or not data_dict or not frecuencia:
        return None, 'd-none', freq_options

    # deshabilitamos la opción de minutos y segundos en el caso de tener el fabricante de E-Redes habilitado.
    opciones = [dict(opt) for opt in freq_options]
    if "E-Redes" in fabricantes:
        # Deshabilitar cl1 y cl2
        for opt in opciones:
            if opt["label"] in ["Segundos", "Minutos"]:
                opt["disabled"] = True
    
    fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            #subplot_titles=("Potencia Total", "Potencia por Fase"),
            vertical_spacing=0.08
    )
    status = True
    for fab in fabricantes:
        df = data_dict.get(fab)
        status = plot_df(fig, df, frecuencia, fab, potencias)
        if not status:
            break
    
    if status:
        return fig, '', opciones
    return fig, 'd-none', opciones

if __name__ == '__main__':
    app.run(debug=True, port=5500)
