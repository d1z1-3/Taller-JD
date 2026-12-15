const toggle = document.querySelector('#eye');
const password = document.querySelector('#id_password');
toggle.hidden = false;
toggle.addEventListener('click', () => {
    const show = password.type === 'password';
    password.type = show ? 'text' : 'password';
    toggle.title = show ? 'Ocultar contraseña' : 'Mostrar contraseña';
    toggle.setAttribute('aria-label', toggle.title);
    toggle.setAttribute('aria-pressed', String(show));
});

const clock = document.querySelector('time');
const formatter = new Intl.DateTimeFormat('es-CO', {
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23'
});
function updateClock() {
    clock.textContent = formatter.format(new Date());
}
updateClock();
setInterval(updateClock, 1000);
