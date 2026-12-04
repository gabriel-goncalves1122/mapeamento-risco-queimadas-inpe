(function () {
    const DESIGN_WIDTH = 1920;
    const DESIGN_HEIGHT = 1080;

    function fitStage() {
        const stage = document.querySelector('.deck-stage');
        if (!stage) return;
        const vw = window.innerWidth;
        const vh = window.innerHeight;
        const scale = Math.min(vw / DESIGN_WIDTH, vh / DESIGN_HEIGHT);
        const left = (vw - DESIGN_WIDTH * scale) / 2;
        const top = (vh - DESIGN_HEIGHT * scale) / 2;
        stage.style.transform = `translate(${left}px, ${top}px) scale(${scale})`;
    }

    function setupNavigation() {
        const body = document.body;
        const prevUrl = body.dataset.prev || '';
        const nextUrl = body.dataset.next || '';
        const indexUrl = body.dataset.index || 'slide_01.html';
        const drawer = document.querySelector('.notes-drawer');
        const notesBtn = document.querySelector('[data-action="toggle-notes"]');
        const fullBtn = document.querySelector('[data-action="fullscreen"]');

        if (notesBtn && drawer) {
            notesBtn.addEventListener('click', function () {
                drawer.classList.toggle('open');
            });
        }

        if (fullBtn) {
            fullBtn.addEventListener('click', function () {
                if (!document.fullscreenElement) {
                    document.documentElement.requestFullscreen?.();
                } else {
                    document.exitFullscreen?.();
                }
            });
        }

        document.addEventListener('keydown', function (ev) {
            if (ev.target && ['INPUT', 'TEXTAREA'].includes(ev.target.tagName)) return;

            if (ev.key === 'ArrowRight' || ev.key === ' ' || ev.key === 'PageDown') {
                if (nextUrl) {
                    ev.preventDefault();
                    window.location.href = nextUrl;
                }
            } else if (ev.key === 'ArrowLeft' || ev.key === 'PageUp') {
                if (prevUrl) {
                    ev.preventDefault();
                    window.location.href = prevUrl;
                }
            } else if (ev.key === 'Home') {
                ev.preventDefault();
                window.location.href = indexUrl;
            } else if (ev.key === 'n' || ev.key === 'N') {
                if (drawer) {
                    ev.preventDefault();
                    drawer.classList.toggle('open');
                }
            } else if (ev.key === 'f' || ev.key === 'F') {
                ev.preventDefault();
                if (!document.fullscreenElement) {
                    document.documentElement.requestFullscreen?.();
                } else {
                    document.exitFullscreen?.();
                }
            }
        });
    }

    window.addEventListener('resize', fitStage);
    window.addEventListener('DOMContentLoaded', function () {
        fitStage();
        setupNavigation();
    });
    fitStage();
})();
