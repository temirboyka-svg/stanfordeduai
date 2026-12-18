(function () {
    var toggle = document.querySelector('[data-sidebar-toggle]');
    if (!toggle) return;

    var sidebar = document.getElementById(toggle.getAttribute('aria-controls'));
    if (!sidebar) return;

    sidebar.querySelectorAll('a').forEach(function (link) {
        if (link.pathname === window.location.pathname) {
            link.setAttribute('aria-current', 'page');
        }
    });

    function setOpen(isOpen) {
        sidebar.classList.toggle('is-open', isOpen);
        toggle.setAttribute('aria-expanded', String(isOpen));
        toggle.setAttribute(
            'aria-label',
            isOpen ? 'Menyuni yopish' : 'Menyuni ochish'
        );
    }

    toggle.addEventListener('click', function () {
        setOpen(!sidebar.classList.contains('is-open'));
    });

    sidebar.querySelectorAll('a').forEach(function (link) {
        link.addEventListener('click', function () {
            setOpen(false);
        });
    });

    document.addEventListener('click', function (event) {
        if (
            sidebar.classList.contains('is-open')
            && !sidebar.contains(event.target)
        ) {
            setOpen(false);
        }
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') setOpen(false);
    });

    window.addEventListener('resize', function () {
        if (window.innerWidth > 700) setOpen(false);
    });
})();
