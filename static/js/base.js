/* Закрытие dropdown при клике вне */
document.addEventListener('click', function (e) {
    document.querySelectorAll('.dropdown.show, .dropdown-submenu.show').forEach(function (el) {
        if (!el.contains(e.target)) el.classList.remove('show');
    });
});

/* Авто-направление вложенных dropdown */
/* function adjustSubmenus(root) {
    var scope = root || document;
    scope.querySelectorAll('.dropdown-submenu').forEach(function (submenu) {
        var menu = submenu.querySelector(':scope > .dropdown-menu');
        if (!menu) return;

        submenu.classList.remove('dropdown-submenu-left');

        var prevDisplay = menu.style.display;
        menu.style.visibility = 'hidden';
        menu.style.display = 'block';

        var menuWidth  = menu.offsetWidth;
        var menuHeight = menu.offsetHeight;

        var parentRect = submenu.getBoundingClientRect();
        var viewportW  = window.innerWidth;
        var viewportH  = window.innerHeight;

        var spaceRight = viewportW - parentRect.right;
        if (spaceRight < menuWidth + 20) {
            submenu.classList.add('dropdown-submenu-left');
        }

        var spaceBelow = viewportH - parentRect.top;
        menu.style.top = '';
        if (spaceBelow < menuHeight + 10) {
            var overflow = (menuHeight + 10) - spaceBelow;
            menu.style.top = (-overflow) + 'px';
        }

        menu.style.display = prevDisplay;
        menu.style.visibility = '';
    });
} */

/* Вертикальная корректировка подменю: если уходит вниз за экран —
   поднимаем вверх, чтобы было видно. Горизонтально — всегда влево (CSS). */
function adjustSubmenus(root) {
    var scope = root || document;
    scope.querySelectorAll('.dropdown-submenu').forEach(function (submenu) {
        var menu = submenu.querySelector(':scope > .dropdown-menu');
        if (!menu) return;

        var prevDisplay = menu.style.display;
        menu.style.visibility = 'hidden';
        menu.style.display = 'block';

        var menuHeight = menu.offsetHeight;
        var parentRect = submenu.getBoundingClientRect();
        var viewportH  = window.innerHeight;

        var spaceBelow = viewportH - parentRect.top;
        menu.style.top = '';
        if (spaceBelow < menuHeight + 10) {
            var overflow = (menuHeight + 10) - spaceBelow;
            menu.style.top = (-overflow) + 'px';
        }

        menu.style.display = prevDisplay;
        menu.style.visibility = '';
    });
}

document.querySelectorAll('.dropdown-submenu').forEach(function (submenu) {
    submenu.addEventListener('mouseenter', function () {
        adjustSubmenus(submenu.parentElement);
    });
});
document.querySelectorAll('.dropdown').forEach(function (dropdown) {
    dropdown.addEventListener('mouseenter', function () {
        adjustSubmenus(dropdown);
    });
});
window.addEventListener('resize', function () {
    document.querySelectorAll('.dropdown.show, .dropdown-submenu.show').forEach(function (el) {
        adjustSubmenus(el);
    });
});