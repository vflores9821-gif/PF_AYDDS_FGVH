(function () {
  // menú en móvil
  document.querySelectorAll('[data-menu]').forEach(function (b) {
    b.addEventListener('click', function () { document.getElementById('lateral').classList.toggle('abierto'); });
  });

  // confirmación antes de enviar formularios delicados
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) { if (!confirm(f.dataset.confirm)) e.preventDefault(); });
  });

  // renglones extra en las cédulas
  document.querySelectorAll('[data-agregar]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var pref = btn.dataset.agregar;
      var total = document.getElementById('id_' + pref + '-TOTAL_FORMS');
      var n = parseInt(total.value, 10);
      var plantilla = document.querySelector('template[data-vacio="' + pref + '"]');
      var html = plantilla.innerHTML.replace(/__prefix__/g, n);
      document.querySelector('table[data-formset="' + pref + '"] tbody').insertAdjacentHTML('beforeend', html);
      total.value = n + 1;
    });
  });

  // atajos de fechas en reportes
  document.querySelectorAll('[data-rango]').forEach(function (b) {
    b.addEventListener('click', function () {
      var hoy = new Date(), ini = new Date(hoy);
      if (b.dataset.rango === 'semana') { var d = (hoy.getDay() + 6) % 7; ini.setDate(hoy.getDate() - d); }
      else { ini = new Date(hoy.getFullYear(), hoy.getMonth(), 1); }
      var f = function (x) { return x.getFullYear() + '-' + String(x.getMonth() + 1).padStart(2, '0') + '-' + String(x.getDate()).padStart(2, '0'); };
      document.getElementById('id_desde').value = f(ini);
      document.getElementById('id_hasta').value = f(hoy);
    });
  });
})();
