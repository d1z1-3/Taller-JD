const toggle = document.querySelector('.toggle');
const menu = document.querySelector('#principal');
const profile = document.querySelector('.profile');
const compact = window.matchMedia('(max-width: 800px)');

function showMenu(open) {
    toggle.setAttribute('aria-expanded', String(open));
    menu.hidden = compact.matches && !open;
}
function resizeMenu() {
    toggle.hidden = !compact.matches;
    showMenu(false);
}
resizeMenu();
compact.addEventListener('change', resizeMenu);
toggle.addEventListener('click', () => showMenu(menu.hidden));

document.querySelectorAll('[data-modulo]').forEach(link => {
    link.addEventListener('click', () => {
        showMenu(true);
        const group = document.getElementById(link.dataset.modulo);
        group.open = true;
        group.querySelector('summary').focus();
    });
});
document.addEventListener('click', event => {
    if (!profile.contains(event.target) || event.target.closest('.profile-list a')) {
        profile.open = false;
    }
});
document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    if (profile.open) {
        profile.open = false;
        profile.querySelector('summary').focus();
    } else if (compact.matches && !menu.hidden) {
        showMenu(false);
        toggle.focus();
    }
});
