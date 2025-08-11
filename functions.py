import pandas as pd
from plotly.subplots import make_subplots
import plotly.graph_objects as go
import numpy as np
import io
from graph_config import FABRICANTE_CONFIG

def redondear_al_multiplo(valor, multiplo=5):
    return multiplo * np.ceil(valor / multiplo)

def load_data_emporia(decoded_data):
    data = io.StringIO(decoded_data.decode('utf-8'))
    df = pd.read_csv(data, parse_dates=['Time Bucket (Europe/Budapest)'], dayfirst=False)

    df = df.rename(columns={
        'Time Bucket (Europe/Budapest)': 'Fecha',
        'Not Named-Mains_A (kWatts)': 'PotA (KW)',
        'Not Named-Mains_B (kWatts)': 'PotB (KW)',
        'Not Named-Mains_C (kWatts)': 'PotC (KW)',
        })
    df.iloc[:,1:4] = df.iloc[:,1:4].replace(to_replace=["No CT"], value=0).astype(float) 
    df.iloc[:,1:4] = df.iloc[:,1:4].astype(float)
    df['power'] = df['PotA (KW)'] + df['PotB (KW)'] + df['PotC (KW)']
    return df

def load_data_current_cost(decoded_data):
    data = io.StringIO(decoded_data.decode('utf-8'))
    df = pd.read_csv(data, parse_dates=['Fecha'], dayfirst=True)

    df = df.rename(columns={
    'Pot1 (W)': 'PotA (KW)',
    'Pot2 (W)': 'PotB (KW)',
    'Pot3 (W)': 'PotC (KW)',
    })
    df.iloc[:,3:6] = df.iloc[:,3:6]/1000
    df['power'] = df.iloc[:,3:6].sum(axis=1)
    return df

def load_data_raconT(decoded_data):
    data = io.StringIO(decoded_data.decode('utf-8'))
    df = pd.read_csv(data, sep=";")
    df["Date"] = df["Date"].astype(str)
    df["Time"] = df["Time"].astype(str)
    df["Date"] = pd.to_datetime(df["Date"]+ " "+df["Time"], dayfirst=True)
    df = df.drop(columns=["Time"])
    df = df.rename(columns={
        'Date': 'Fecha',
        'P medio L1': 'PotA (KW)',
        'P medio L2': 'PotB (KW)',
        'P medio L3': 'PotC (KW)',
        'P medio Total': 'power',
    })
    df.iloc[:,1:5] = df.iloc[:,1:5]/1000
    return df


def load_data_eredes(decoded_data):
    data = io.StringIO(decoded_data.decode('utf-8'))
    df = pd.read_csv(data, sep=";")
    # Convertir la tabla en formato largo
    df_long = pd.melt(df,
        id_vars=['FECHA', 'HORA'],
        value_vars=['CONSUMO_m00_KWH', 'CONSUMO_m15_KWH', 'CONSUMO_m30_KWH', 'CONSUMO_m45_KWH'],
        var_name='MINUTO',
        value_name='CONSUMO_KWH'
    )

    # Extraer el minuto desde el nombre de la columna
    df_long['MINUTO'] = df_long['MINUTO'].str.extract(r'm(\d+)_')[0].astype(int)
    # Crear columna datetime
    df_long['datetime'] = pd.to_datetime(df_long['FECHA'], dayfirst=True) + pd.to_timedelta(df_long['HORA'] - 1, unit='h') + pd.to_timedelta(df_long['MINUTO'], unit='m')
    # Seleccionar columnas finales y ordenar
    df_resultado = df_long[['datetime', 'CONSUMO_KWH']].sort_values('datetime').reset_index(drop=True)
    # Mostrar resultado
    df = df_resultado.rename(columns={
        'datetime': 'Fecha',
        'CONSUMO_KWH': 'consumo',
    })
    return df

def calc_consumo(df, x_label, y_label, freq="D"):
    delta = '15min' if freq == 'Q' else '1' + freq
    df_resampled = df.set_index(x_label).resample(delta).agg({y_label: 'mean'})
    df_resampled[y_label] = (df_resampled[y_label] * pd.to_timedelta(delta).total_seconds()) / 3600
    df_resampled = df_resampled.reset_index()
    return df_resampled

def calc_consumo_eredes(df, x_label, y_label="consumo", freq='Q'):
    if freq in ['h', 'D', 'W', 'ME', 'YE']:
        df_resampled = df.groupby(pd.Grouper(key=x_label, freq=freq))[y_label].sum()
        return df_resampled.reset_index()
    else:
        return df
                        

# Crear una columna de fecha redondeada por diferentes frecuencias
def agregar_consumo(df, freq, x_label, y_label):
    
    valid_freqs = ['h', 'D', 'W', 'Q']
    if freq in ['ME', 'YE']:
        df_day = calc_consumo(df, x_label, y_label)
        df_resampled = df_day.groupby(pd.Grouper(key=x_label, freq=freq))[y_label].sum()
        return df_resampled.reset_index()
        
    elif freq in valid_freqs:
        return calc_consumo(df, x_label, y_label, freq)
    else:    
        raise ValueError(f"Frecuencia no válida. Use una de: {valid_freqs}")

def plot_consume(fig, df, frecuencia, fabricante, x_label, y_label, row, col, name=None, color = 'royalblue', e_redes=False):
    df_agg = agregar_consumo(df, frecuencia, x_label, y_label) if not e_redes else calc_consumo_eredes(df, x_label,freq=frecuencia)
    label_name = name if name is not None else y_label
    
    if frecuencia in ['Q','h']:
        df_agg['fecha_str'] = df_agg['Fecha'].dt.date.astype(str)
        df_agg['hora_str'] = df_agg['Fecha'].dt.time.astype(str)
        fig.add_trace(go.Bar(
            x=df_agg[x_label], y=df_agg[y_label], 
            name=label_name,
            customdata=df_agg[['fecha_str', 'hora_str']],
            hovertemplate=
                f"{fabricante}<br>" +
                "fecha: %{customdata[0]}<br>" +
                "hora: %{customdata[1]}<br>" +
                "Consumo: %{y} KWh<extra></extra>",
            marker_color=color), 
            row=row, 
            col=col
        )
    elif frecuencia in ['D', 'W']:
        df_agg['fecha_str'] = df_agg['Fecha'].dt.date.astype(str)
        fig.add_trace(go.Bar(
            x=df_agg[x_label], y=df_agg[y_label], 
            name=label_name,
            customdata=df_agg[['fecha_str']],
            hovertemplate=
                f"{fabricante}<br>" +
                "fecha: %{customdata[0]}<br>" +
                "Consumo: %{y} KWh<extra></extra>",
            marker_color=color), 
            row=row, 
            col=col
        )
    else:
        if frecuencia == 'ME':
            df_agg['fecha_str'] = df_agg['Fecha'].dt.strftime('%m/%Y') 
        else:  
            df_agg['fecha_str'] = df_agg['Fecha'].dt.strftime('%Y')    
        fig.add_trace(go.Bar(
            x=df_agg['fecha_str'], y=df_agg[y_label], 
            name=label_name,
            customdata=df_agg[['fecha_str']],
            hovertemplate=
                f"{fabricante}<br>" +
                "Periodo: %{customdata[0]}<br>" +
                "Consumo: %{y:.2f} kWh<extra></extra>",
            marker_color=color), 
            row=row, 
            col=col
        )

def plot_potencia(fig, df, frecuencia, x_label, y_label, row, col, name=None, color = 'royalblue', width = 2, grid=False):
    df_agg = df.copy()
    if frecuencia == "Q":
        df_agg[x_label] = df_agg[x_label].dt.floor(freq='15min')
    else:
        df_agg[x_label] = df_agg[x_label].dt.floor(freq=frecuencia)
    df_agg = df_agg.groupby(x_label)[y_label].mean().reset_index()
    df_agg['fecha_str'] = df_agg[x_label].dt.date.astype(str)
    df_agg['hora_str'] = df_agg[x_label].dt.time.astype(str)
    label_name = name if name is not None else y_label
    fig.add_trace(go.Scatter(
        x=df_agg[x_label], y=df_agg[y_label], 
        name=label_name,
        customdata=df_agg[['fecha_str', 'hora_str']],
        hovertemplate=
            "fecha: %{customdata[0]}<br>" +
            "hora: %{customdata[1]}<br>" +
            "Potencia: %{y} KW<extra></extra>",
        line=dict(color=color, width=width)), row=row, col=col)
    if (grid):
        valor_max = np.max(df_agg[y_label])
        dtick = redondear_al_multiplo(valor_max // 5, 5)
        fig.update_yaxes(dtick=dtick, tickmode='linear', showgrid=True, row=row, col=col)


def set_fig_features(fig, fabricante = None):
    fig.update_layout(
        legend=dict(
            orientation="h",       # Horizontal
            yanchor="bottom",
            y=1,                 # Posición vertical (más alto que 1.0 para estar sobre el gráfico)
            xanchor="center",
            x=0.5                  # Centrada horizontalmente
        ),
        margin=dict(l=5, r=5, t=40, b=5)  # Aumenta margen superior para dar espacio a la leyenda
    )
    if fabricante is not None:
        fig.update_xaxes(showticklabels=True, row=1, col=1)
    



def plot_df (fig, df_global, frecuencia, fabricante = "Emporia", potencias = []):
    values = ["power",  "PotA (KW)",  "PotB (KW)",  "PotC (KW)"]
    if len(potencias) == 0:  # Ninguna opción fue marcada.
        return False
    if fabricante =="E-Redes":
        valid_freqs = ['h', 'D', 'W', 'Q', 'ME', 'YE']
        if frecuencia in valid_freqs and 0 in potencias:
            plot_consume(fig, df_global, frecuencia, fabricante,"Fecha", "consumo", 1, 1, color=FABRICANTE_CONFIG[fabricante]["color"][0], name=FABRICANTE_CONFIG[fabricante]["label_name_consumo"][0], e_redes=True)
            set_fig_features(fig, fabricante)  
            return True
        return False

    if frecuencia in ['s', 'min']:  # Segundos o minutos
        for index in potencias:
            row = 1 if index == 0 else 2
            plot_potencia(fig, df_global, frecuencia, "Fecha", values[index], row, 1, color=FABRICANTE_CONFIG[fabricante]["color"][index], name=FABRICANTE_CONFIG[fabricante]["label_name"][index],grid=True)

    else:  # Horas o más
        for index in potencias:
            row = 1 if index == 0 else 2
            plot_consume(fig, df_global, frecuencia, fabricante, "Fecha", values[index], row, 1, color=FABRICANTE_CONFIG[fabricante]["color"][index], name=FABRICANTE_CONFIG[fabricante]["label_name_consumo"][index])
        
    set_fig_features(fig)  
    return True 
    