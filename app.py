
import streamlit as st
import pandas as pd
from datetime import datetime
from typing import List, Dict
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text, Enum
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.exc import IntegrityError
from contextlib import contextmanager

# -------------- Config --------------
st.set_page_config(page_title="Palta Manager", page_icon="🥑", layout="wide")

# -------------- DB Setup --------------
from functools import lru_cache

Base = declarative_base()

@lru_cache(maxsize=1)
def get_engine():
    # SQLite local file
    engine = create_engine("sqlite:///palta.db", connect_args={"check_same_thread": False})
    return engine

@lru_cache(maxsize=1)
def get_Session():
    engine = get_engine()
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return Session

@contextmanager
def get_session_scope():
    Session = get_Session()
    session = Session()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        raise
    finally:
        session.close()

# -------------- Models --------------
class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    rut = Column(String(20), nullable=True, unique=False)
    phone = Column(String(50), nullable=True)
    email = Column(String(120), nullable=True)
    address = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.now)

    orders = relationship("Order", back_populates="customer")

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False, unique=True)
    sku = Column(String(50), nullable=True, unique=False)
    unit = Column(String(10), default="kg")  # kg por defecto
    price = Column(Float, default=0.0)       # precio por unidad (CLP)
    stock_qty = Column(Float, default=0.0)   # stock disponible en "unit"
    created_at = Column(DateTime, default=datetime.now)

    items = relationship("OrderItem", back_populates="product")
    movements = relationship("InventoryMovement", back_populates="product")

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    status = Column(String(20), default="CREADA")  # CREADA, ENTREGADA, ANULADA
    total = Column(Float, default=0.0)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.now)

    customer = relationship("Customer", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    qty = Column(Float, nullable=False)     # cantidad en unit
    price = Column(Float, nullable=False)   # precio unitario al momento
    line_total = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.now)

    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="items")

class InventoryMovement(Base):
    __tablename__ = "inventory_movements"
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    movement_type = Column(String(10), nullable=False)  # IN / OUT / ADJ
    qty = Column(Float, nullable=False)                 # positivo = agrega, negativo = descuenta
    reason = Column(Text, nullable=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.now)

    product = relationship("Product", back_populates="movements")

def init_db():
    engine = get_engine()
    Base.metadata.create_all(engine)
    # Semillas básicas si no hay productos
    with get_session_scope() as s:
        if s.query(Product).count() == 0:
            p1 = Product(name="Palta Hass", sku="PALTA-HASS", unit="kg", price=3490, stock_qty=0)
            s.add(p1)

# -------------- Utils --------------
def clp(v):
    try:
        return f"$ {int(round(float(v))):,}".replace(",", ".")
    except:
        return f"$ {v}"

def df_display(df: pd.DataFrame, height=260):
    st.dataframe(df, use_container_width=True, height=height)

def refresh_key(prefix=""):
    import random
    return f"{prefix}_{random.randint(1000,9999)}"

# -------------- Pages --------------
def page_clientes():
    st.subheader("👥 Clientes")

    with st.expander("➕ Agregar cliente", expanded=True):
        with st.form("form_add_customer", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input("Nombre/Razón Social *")
                rut = st.text_input("RUT (opcional)")
                phone = st.text_input("Teléfono")
            with col2:
                email = st.text_input("Email")
                address = st.text_area("Dirección")
                notes = st.text_area("Notas")
            submitted = st.form_submit_button("Guardar cliente")
            if submitted:
                if not name.strip():
                    st.error("El nombre es obligatorio.")
                else:
                    with get_session_scope() as s:
                        c = Customer(name=name.strip(), rut=rut.strip() or None, phone=phone.strip() or None,
                                     email=email.strip() or None, address=address.strip() or None,
                                     notes=notes.strip() or None)
                        s.add(c)
                    st.success("Cliente guardado correctamente ✅")

    st.markdown("#### 📋 Listado de clientes")
    q = st.text_input("Buscar por nombre, RUT, teléfono o email")
    with get_session_scope() as s:
        qry = s.query(Customer)
        if q:
            like = f"%{q}%"
            qry = qry.filter(
                (Customer.name.ilike(like)) | (Customer.rut.ilike(like)) |
                (Customer.phone.ilike(like)) | (Customer.email.ilike(like))
            )
        rows = qry.order_by(Customer.created_at.desc()).all()
    data = [{
        "ID": c.id,
        "Nombre": c.name,
        "RUT": c.rut or "",
        "Teléfono": c.phone or "",
        "Email": c.email or "",
        "Dirección": (c.address or "")[:60],
        "Creado": c.created_at.strftime("%Y-%m-%d %H:%M")
    } for c in rows]
    df = pd.DataFrame(data)
    df_display(df)

def page_productos():
    st.subheader("📦 Productos e Inventario")
    with st.expander("➕ Agregar producto", expanded=False):
        with st.form("form_add_product", clear_on_submit=True):
            col1, col2, col3 = st.columns(3)
            with col1:
                name = st.text_input("Nombre *")
                sku = st.text_input("SKU")
            with col2:
                unit = st.text_input("Unidad", value="kg")
                price = st.number_input("Precio unitario (CLP)", min_value=0.0, step=100.0, value=3490.0)
            with col3:
                stock = st.number_input("Stock inicial", min_value=0.0, step=0.1, value=0.0)
            submitted = st.form_submit_button("Guardar producto")
            if submitted:
                if not name.strip():
                    st.error("El nombre es obligatorio.")
                else:
                    try:
                        with get_session_scope() as s:
                            p = Product(name=name.strip(), sku=sku.strip() or None, unit=unit.strip() or "kg",
                                        price=float(price), stock_qty=float(stock))
                            s.add(p)
                            if stock != 0:
                                mov = InventoryMovement(product=p, movement_type="IN", qty=float(stock),
                                                        reason="Stock inicial")
                                s.add(mov)
                        st.success("Producto guardado correctamente ✅")
                    except IntegrityError:
                        st.error("Ya existe un producto con ese nombre.")

    # Ajuste de inventario rápido
    st.markdown("#### 🔧 Ajustes de inventario")
    with get_session_scope() as s:
        prods = s.query(Product).order_by(Product.name.asc()).all()
    prod_map = {f"{p.name} (stock: {p.stock_qty:.2f} {p.unit})": p.id for p in prods}
    if not prod_map:
        st.info("No hay productos aún.")
    else:
        colA, colB, colC = st.columns(3)
        with colA:
            prod_label = st.selectbox("Producto", list(prod_map.keys()))
            prod_id = prod_map[prod_label]
        with colB:
            mov_type = st.selectbox("Tipo de movimiento", ["IN", "OUT", "ADJ"])
        with colC:
            qty = st.number_input("Cantidad", min_value=0.0, step=0.1, value=1.0)
        reason = st.text_input("Motivo (ej: compra, merma, ajuste)")
        if st.button("Aplicar movimiento"):
            with get_session_scope() as s:
                p = s.get(Product, prod_id)
                signed_qty = float(qty)
                if mov_type in ["OUT", "ADJ"]:
                    # OUT: descuenta; ADJ puede ser positivo o negativo según qty pero aquí lo tratamos como +/- manual
                    if mov_type == "OUT":
                        signed_qty = -abs(signed_qty)
                    else:
                        # Para ADJ, permitir negativo si el usuario quiere
                        signed_qty = signed_qty if reason.strip().lower().startswith("+") else -abs(signed_qty) if reason.strip().startswith("-") else signed_qty
                # Validación de stock no negativo
                new_stock = float(p.stock_qty) + signed_qty
                if new_stock < -1e-9:
                    st.error("Movimiento inválido: stock quedaría negativo.")
                else:
                    p.stock_qty = new_stock
                    mov = InventoryMovement(product_id=prod_id, movement_type=mov_type, qty=signed_qty, reason=reason or None)
                    s.add(mov)
                    st.success(f"Movimiento aplicado. Stock actual: {p.stock_qty:.2f} {p.unit}")

    st.markdown("#### 📋 Listado de productos")
    with get_session_scope() as s:
        rows = s.query(Product).order_by(Product.name.asc()).all()
    df = pd.DataFrame([{
        "ID": p.id,
        "Nombre": p.name,
        "SKU": p.sku or "",
        "Unidad": p.unit,
        "Precio": clp(p.price),
        "Stock": round(p.stock_qty, 2),
        "Creado": p.created_at.strftime("%Y-%m-%d %H:%M")
    } for p in rows])
    df_display(df)

def ensure_cart():
    if "cart" not in st.session_state:
        st.session_state.cart = []  # cada item: {product_id, name, qty, price, subtotal}

def page_pedidos():
    st.subheader("🧾 Ingresar pedido")
    ensure_cart()

    # Elegir cliente o crear rápido
    with get_session_scope() as s:
        customers = s.query(Customer).order_by(Customer.name.asc()).all()
    options = ["➕ Crear cliente rápido"] + [f"{c.name} (ID {c.id})" for c in customers]
    choice = st.selectbox("Cliente", options)

    quick_customer_id = None
    if choice == "➕ Crear cliente rápido":
        with st.form("form_quick_customer", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                q_name = st.text_input("Nombre/Razón Social *")
                q_rut = st.text_input("RUT (opcional)")
                q_phone = st.text_input("Teléfono")
            with col2:
                q_email = st.text_input("Email")
                q_address = st.text_input("Dirección")
            submitted = st.form_submit_button("Crear y usar")
            if submitted:
                if not q_name.strip():
                    st.error("El nombre es obligatorio.")
                else:
                    with get_session_scope() as s:
                        c = Customer(name=q_name.strip(), rut=q_rut.strip() or None, phone=q_phone.strip() or None,
                                     email=q_email.strip() or None, address=q_address.strip() or None)
                        s.add(c)
                        s.flush()
                        quick_customer_id = c.id
                    st.success(f"Cliente creado: {q_name} ✅")
    else:
        # obtener id desde texto
        import re
        m = re.search(r"ID (\d+)", choice)
        if m:
            quick_customer_id = int(m.group(1))

    st.markdown("---")

    # Agregar productos al carrito
    with get_session_scope() as s:
        prods = s.query(Product).order_by(Product.name.asc()).all()
    if not prods:
        st.info("Primero agrega productos en la sección 'Productos e Inventario'.")
        return

    col1, col2, col3, col4 = st.columns([3,2,2,2])
    with col1:
        prod_label = st.selectbox("Producto", [f"{p.name} (stock {p.stock_qty:.2f} {p.unit})" for p in prods], key="prod_select")
        selected = prods[[f"{p.name} (stock {p.stock_qty:.2f} {p.unit})" for p in prods].index(prod_label)]
    with col2:
        qty = st.number_input(f"Cantidad ({selected.unit})", min_value=0.1, step=0.1, value=1.0, key="qty_in")
    with col3:
        price = st.number_input("Precio unitario (CLP)", min_value=0.0, step=100.0, value=float(selected.price), key="price_in")
    with col4:
        add_it = st.button("Agregar al carrito", key="btn_add_cart")
        if add_it:
            if qty <= 0:
                st.error("Cantidad debe ser > 0")
            elif qty > selected.stock_qty + 1e-9:
                st.error("No hay stock suficiente.")
            else:
                item = {
                    "product_id": selected.id,
                    "name": selected.name,
                    "qty": float(qty),
                    "price": float(price),
                    "subtotal": float(qty) * float(price)
                }
                st.session_state.cart.append(item)
                st.success(f"{selected.name} agregado.")

    # Mostrar carrito
    if st.session_state.cart:
        st.markdown("#### 🛒 Carrito")
        cart_df = pd.DataFrame(st.session_state.cart)
        cart_df["subtotal_clp"] = cart_df["subtotal"].apply(clp)
        df_display(cart_df[["name","qty","price","subtotal_clp"]])
        colA, colB = st.columns(2)
        with colA:
            if st.button("Vaciar carrito"):
                st.session_state.cart = []
                st.info("Carrito vaciado.")
        with colB:
            notes = st.text_area("Notas del pedido (opcional)")
            total = sum(x["subtotal"] for x in st.session_state.cart)
            st.metric("Total", clp(total))
            if st.button("Confirmar pedido y rebajar stock ✅"):
                if not quick_customer_id:
                    st.error("Debes seleccionar o crear un cliente.")
                else:
                    # Guardar pedido
                    with get_session_scope() as s:
                        # Validar stock de todos nuevamente
                        for it in st.session_state.cart:
                            p = s.get(Product, it["product_id"])
                            if p.stock_qty < it["qty"] - 1e-9:
                                st.error(f"Stock insuficiente para {p.name}.")
                                return
                        # Crear order + items
                        o = Order(customer_id=quick_customer_id, status="CREADA", total=0.0, notes=notes or None)
                        s.add(o)
                        s.flush()
                        order_total = 0.0
                        for it in st.session_state.cart:
                            line_total = float(it["qty"]) * float(it["price"])
                            oi = OrderItem(order_id=o.id, product_id=it["product_id"], qty=float(it["qty"]),
                                           price=float(it["price"]), line_total=line_total)
                            s.add(oi)
                            order_total += line_total
                            # Rebajar stock + movimiento OUT
                            p = s.get(Product, it["product_id"])
                            p.stock_qty = float(p.stock_qty) - float(it["qty"])
                            mov = InventoryMovement(product_id=p.id, movement_type="OUT", qty=-float(it["qty"]),
                                                    reason=f"Venta (Orden #{o.id})", order_id=o.id)
                            s.add(mov)
                        o.total = order_total
                    st.success(f"Pedido #{o.id} creado. Total: {clp(order_total)}")
                    st.session_state.cart = []

    # Últimos pedidos (vista rápida)
    st.markdown("#### 📦 Últimos pedidos")
    with get_session_scope() as s:
        orders = s.query(Order).order_by(Order.created_at.desc()).limit(20).all()
    data = [{
        "ID": o.id,
        "Cliente": o.customer.name if o.customer else "—",
        "Fecha": o.created_at.strftime("%Y-%m-%d %H:%M"),
        "Estado": o.status,
        "Total": clp(o.total)
    } for o in orders]
    df_display(pd.DataFrame(data))

def page_reportes():
    st.subheader("📈 Reportes")

    with get_session_scope() as s:
        # Movimientos recientes
        moves = s.query(InventoryMovement).order_by(InventoryMovement.created_at.desc()).limit(50).all()
        orders = s.query(Order).order_by(Order.created_at.desc()).limit(50).all()
        products = s.query(Product).order_by(Product.name.asc()).all()

    st.markdown("#### 🔄 Últimos movimientos de inventario")
    mv = pd.DataFrame([{
        "Fecha": m.created_at.strftime("%Y-%m-%d %H:%M"),
        "Producto": next((p.name for p in products if p.id == m.product_id), m.product_id),
        "Tipo": m.movement_type,
        "Cantidad": m.qty,
        "Motivo": m.reason or "",
        "Orden": m.order_id or ""
    } for m in moves])
    df_display(mv)

    st.markdown("#### 🧾 Últimos pedidos")
    od = pd.DataFrame([{
        "ID": o.id,
        "Fecha": o.created_at.strftime("%Y-%m-%d %H:%M"),
        "Cliente": o.customer.name if o.customer else "—",
        "Estado": o.status,
        "Total": clp(o.total)
    } for o in orders])
    df_display(od)

    st.markdown("#### ⚠️ Stock bajo")
    min_stock = st.number_input("Umbral de stock bajo (ej: 5 kg)", min_value=0.0, step=0.5, value=5.0)
    low = [p for p in products if p.stock_qty <= min_stock]
    if low:
        low_df = pd.DataFrame([{"Producto": p.name, "Stock": round(p.stock_qty, 2), "Unidad": p.unit, "Precio": clp(p.price)} for p in low])
        df_display(low_df)
    else:
        st.success("No hay productos bajo el umbral seleccionado.")

    # Exportaciones simples
    st.markdown("#### ⬇️ Exportar datos")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Exportar productos a CSV"):
            df = pd.DataFrame([{
                "id": p.id, "name": p.name, "sku": p.sku, "unit": p.unit,
                "price": p.price, "stock_qty": p.stock_qty, "created_at": p.created_at
            } for p in products])
            st.download_button("Descargar productos.csv", data=df.to_csv(index=False).encode("utf-8"), file_name="productos.csv", mime="text/csv")
    with col2:
        if st.button("Exportar pedidos a CSV"):
            df = pd.DataFrame([{
                "id": o.id, "customer": (o.customer.name if o.customer else None), "total": o.total,
                "status": o.status, "created_at": o.created_at
            } for o in orders])
            st.download_button("Descargar pedidos.csv", data=df.to_csv(index=False).encode("utf-8"), file_name="pedidos.csv", mime="text/csv")
    with col3:
        if st.button("Exportar movimientos a CSV"):
            df = mv.rename(columns={"Fecha":"created_at","Producto":"product","Tipo":"movement_type","Cantidad":"qty","Motivo":"reason","Orden":"order_id"})
            st.download_button("Descargar movimientos.csv", data=df.to_csv(index=False).encode("utf-8"), file_name="movimientos.csv", mime="text/csv")

def main():
    init_db()
    st.title("🥑 Palta Manager — Pedidos, Clientes e Inventario")
    st.caption("Sencillo sistema en Streamlit + SQLite.")

    menu = st.sidebar.radio("Navegación", ["Pedidos", "Clientes", "Productos e Inventario", "Reportes"], index=0)
    if menu == "Pedidos":
        page_pedidos()
    elif menu == "Clientes":
        page_clientes()
    elif menu == "Productos e Inventario":
        page_productos()
    else:
        page_reportes()

    st.sidebar.markdown("---")
    st.sidebar.info("Consejo: primero registra productos y carga stock inicial en **Productos e Inventario**.")

if __name__ == "__main__":
    main()
