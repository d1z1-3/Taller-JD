(() => {
    const root = document.documentElement;
    const key = 'taller-jd.tema';

    function savedTheme() {
        try {
            return localStorage.getItem(key) === 'claro' ? 'claro' : 'oscuro';
        } catch {
            return root.dataset.theme || 'oscuro';
        }
    }

    // Aplicar antes del primer renderizado evita un destello al navegar.
    root.dataset.theme = savedTheme();
    document.addEventListener('DOMContentLoaded', () => {
        const button = document.querySelector('.theme-switch');
        let timer;
        function apply(theme) {
            if (root.dataset.theme !== theme) {
                root.classList.add('theme-changing');
                root.dataset.theme = theme;
                clearTimeout(timer);
                timer = setTimeout(() => root.classList.remove('theme-changing'), 500);
            }
            button.title = theme === 'claro' ? 'Activar modo oscuro' : 'Activar modo claro';
            button.setAttribute('aria-label', button.title);
        }

        apply(root.dataset.theme);
        button.hidden = false;
        button.addEventListener('click', () => {
            apply(root.dataset.theme === 'claro' ? 'oscuro' : 'claro');
            try {
                localStorage.setItem(key, root.dataset.theme);
            } catch {
                // El selector sigue funcionando si el navegador bloquea el almacenamiento.
            }
        });
        window.addEventListener('storage', event => {
            if (event.key === key || event.key === null) apply(savedTheme());
        });
        window.addEventListener('pageshow', () => apply(savedTheme()));
    });
})();
