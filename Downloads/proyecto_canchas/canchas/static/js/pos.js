(function () {
  var catalogo = JSON.parse(document.getElementById('catalogo').textContent);
  var grid = document.getElementById('pos-grid');
  var lineas = document.getElementById('pos-lineas');
  var totalEl = document.getElementById('pos-total');
  var carritoEl = document.getElementById('pos-carrito');
  var btnCobrar = document.getElementById('pos-cobrar');
  var tipoActual = 'VENTA';
  var carrito = {}; // id -> {id, cantidad, precio}

  var pesos = function (n) { return '$' + n.toLocaleString('es-MX', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); };
  var porId = function (id) { return catalogo.find(function (p) { return p.id === id; }); };
  var el = function (tag, txt, cls) { var e = document.createElement(tag); if (txt != null) e.textContent = txt; if (cls) e.className = cls; return e; };

  function pintarCatalogo() {
    grid.innerHTML = '';
    var lista = catalogo.filter(function (p) { return p.tipo === tipoActual; });
    if (!lista.length) grid.appendChild(el('p', 'No hay artículos en esta sección.', 'suave'));
    lista.forEach(function (p) {
      var b = el('button', null, 'pos-prod'); b.type = 'button';
      var enCarrito = carrito[p.id] ? carrito[p.id].cantidad : 0;
      if (p.existencias !== null && p.existencias - enCarrito <= 0) b.classList.add('agotado');
      b.appendChild(el('b', p.nombre));
      b.appendChild(el('span', pesos(p.precio) + (p.existencias !== null ? ' · quedan ' + (p.existencias - enCarrito) : '')));
      b.addEventListener('click', function () { agregar(p.id); });
      grid.appendChild(b);
    });
  }

  function agregar(id) {
    var p = porId(id);
    var l = carrito[id] || (carrito[id] = { id: id, cantidad: 0, precio: p.precio });
    if (p.existencias !== null && l.cantidad + 1 > p.existencias) return;
    l.cantidad += 1;
    pintar();
  }

  function cambiar(id, delta) {
    var p = porId(id), l = carrito[id];
    l.cantidad += delta;
    if (l.cantidad <= 0) delete carrito[id];
    else if (p.existencias !== null && l.cantidad > p.existencias) l.cantidad = p.existencias;
    pintar();
  }

  function pintar() {
    lineas.innerHTML = '';
    var total = 0, ids = Object.keys(carrito);
    if (!ids.length) lineas.appendChild(el('p', 'Toca un artículo para agregarlo.', 'suave'));
    ids.forEach(function (k) {
      var l = carrito[k], p = porId(l.id);
      total += l.cantidad * l.precio;
      var fila = el('div', null, 'pos-linea');
      fila.appendChild(el('span', p.nombre));
      fila.appendChild(el('b', pesos(l.cantidad * l.precio)));
      var ctrl = el('div', null, 'ctrl');
      var menos = el('button', '−'); menos.type = 'button'; menos.onclick = function () { cambiar(l.id, -1); };
      var mas = el('button', '+'); mas.type = 'button'; mas.onclick = function () { cambiar(l.id, 1); };
      ctrl.appendChild(menos); ctrl.appendChild(el('span', String(l.cantidad))); ctrl.appendChild(mas);
      if (p.tipo === 'SERVICIO') { // el monto de un cobro se puede ajustar
        var monto = document.createElement('input'); monto.type = 'number'; monto.min = 0; monto.step = '0.01'; monto.value = l.precio;
        monto.title = 'Monto unitario';
        monto.addEventListener('change', function () { l.precio = parseFloat(monto.value) || 0; pintar(); });
        ctrl.appendChild(monto);
      }
      fila.appendChild(ctrl);
      lineas.appendChild(fila);
    });
    totalEl.textContent = pesos(total);
    carritoEl.value = JSON.stringify(ids.map(function (k) { return carrito[k]; }));
    btnCobrar.disabled = !ids.length;
    pintarCatalogo();
  }

  document.querySelectorAll('#pos-tabs a').forEach(function (a) {
    a.addEventListener('click', function (e) {
      e.preventDefault();
      document.querySelectorAll('#pos-tabs a').forEach(function (x) { x.classList.remove('activa'); });
      a.classList.add('activa'); tipoActual = a.dataset.tipo; pintarCatalogo();
    });
  });
  pintar();
})();
