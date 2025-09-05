
# Palta Manager (Streamlit + SQLite)

Pequeña app para gestionar **clientes**, **pedidos** y **inventario** de tu emprendimiento de paltas.

## Cómo ejecutar localmente

1) Crea y activa un entorno virtual (opcional pero recomendado):

```bash
python3 -m venv .venv
source .venv/bin/activate  # en Windows: .venv\Scripts\activate
```

2) Instala dependencias:
```bash
pip install -r requirements.txt
```

3) Ejecuta Streamlit:
```bash
streamlit run app.py
```

La primera vez se creará la base **palta.db** en la misma carpeta. En el sidebar navega entre **Pedidos**, **Clientes**, **Productos e Inventario**, **Reportes**.

## Despliegue rápido (gratuito)

- Sube esta carpeta a un repositorio de GitHub (app.py y requirements.txt).
- Entra a https://share.streamlit.io (Streamlit Community Cloud), conecta tu repo, elige `app.py` y despliega.
- Listo para compartir como un link web.

## Notas
- La app evita dejar stock negativo y registra todos los movimientos en **InventoryMovement**.
- Si quieres agregar más campos (por ejemplo, calibres o categorías), edita el modelo `Product` en `app.py`.
