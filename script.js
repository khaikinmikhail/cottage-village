(() => {
    const header = document.getElementById('header');
    const burger = document.getElementById('burger');
    const nav = document.getElementById('nav');
    const form = document.getElementById('form');

    const onScroll = () => {
        header.classList.toggle('is-scrolled', window.scrollY > 30);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    burger.addEventListener('click', () => {
        nav.classList.toggle('is-open');
    });
    nav.querySelectorAll('a').forEach(link =>
        link.addEventListener('click', () => nav.classList.remove('is-open'))
    );

    const io = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('is-visible');
                io.unobserve(entry.target);
            }
        });
    }, { threshold: 0.12, rootMargin: '0px 0px -50px 0px' });

    document.querySelectorAll('.reveal').forEach(el => io.observe(el));

    const phoneInput = form.querySelector('input[name="phone"]');
    phoneInput.addEventListener('input', (e) => {
        let digits = e.target.value.replace(/\D/g, '').slice(0, 11);
        if (digits.startsWith('8')) digits = '7' + digits.slice(1);
        if (!digits.startsWith('7')) digits = '7' + digits;
        const parts = [
            '+7',
            digits.slice(1, 4),
            digits.slice(4, 7),
            digits.slice(7, 9),
            digits.slice(9, 11),
        ];
        let formatted = parts[0];
        if (parts[1]) formatted += ' (' + parts[1];
        if (parts[1] && parts[1].length === 3) formatted += ')';
        if (parts[2]) formatted += ' ' + parts[2];
        if (parts[3]) formatted += '-' + parts[3];
        if (parts[4]) formatted += '-' + parts[4];
        e.target.value = formatted;
    });

    form.addEventListener('submit', (e) => {
        e.preventDefault();
        const name = form.querySelector('input[name="name"]').value.trim();
        const phone = form.querySelector('input[name="phone"]').value.replace(/\D/g, '');
        if (!name || phone.length < 11) {
            form.querySelector('input:invalid, input[name="phone"]').focus();
            return;
        }
        form.classList.add('is-success');
        setTimeout(() => {
            form.reset();
            form.classList.remove('is-success');
        }, 4000);
    });
})();
