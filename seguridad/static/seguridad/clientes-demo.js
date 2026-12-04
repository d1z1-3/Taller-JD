const boton = document.querySelector('[data-demo]');
if (boton) {
  boton.disabled = false;
  boton.addEventListener('click', () => {
    for (const campo of document.querySelectorAll('.clientes-campos input, .clientes-campos select')) {
      if (!campo.reportValidity()) return;
    }
    document.getElementById('cliente-resultado').textContent = boton.dataset.demo;
  });
}
