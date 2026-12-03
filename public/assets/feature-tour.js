/* Feature tour: a short slide introduction to what CSTUHub can do.
   Read-only: it never calls the API, navigates or changes records. Step-by-step help stays in the manual. */
(() => {
    'use strict';
    if (window.parent !== window) return;
    const assetBase = new URL('.', document.currentScript.src);
    const STORAGE_PREFIX = 'cstuhub.tour-seen.v1:';
    const RANK = ['executive', 'staff', 'coordinator', 'student', 'public'];

    // Each slide reuses a real screenshot from the manual and links to the guide that explains it step by step.
    const SLIDES = [
        { roles: ['public'], guide: 'browse', image: 'board-tabs.jpg',
          th: { title: 'รวมความร่วมมือของหลักสูตรไว้ที่เดียว', text: 'ดูคู่ความร่วมมือ กิจกรรม และข้อตกลง MoU / MoA ของหลักสูตรวิทยาการคอมพิวเตอร์ ธรรมศาสตร์ กดชื่อบนการ์ดเพื่อเปิดรายละเอียด' },
          en: { title: 'All program collaborations in one place', text: 'Browse partner organizations, activities and MoU / MoA agreements of the Computer Science program at Thammasat. Select a card title to open its details.' } },
        { roles: ['public'], guide: 'search', image: 'search.jpg',
          th: { title: 'ค้นหาและกรองได้ทันที', text: 'พิมพ์ชื่อองค์กรหรือกิจกรรมในช่องค้นหาด้านบน แล้วกรองตามประเภท ข้อตกลงที่ยังมีผลหรือสิ้นสุดแล้ว และช่วงวันที่' },
          en: { title: 'Search and filter instantly', text: 'Type an organization or activity name in the search box, then filter by type, current or ended agreements, and date range.' } },
        { roles: ['public'], guide: 'public-comment', image: 'public-comment.jpg',
          th: { title: 'อ่านและแสดงความคิดเห็น', text: 'เปิดรายละเอียดแล้วไปที่แท็บความคิดเห็น ส่งความคิดเห็นได้โดยไม่ต้องเข้าสู่ระบบ และรายงานความเห็นที่ไม่เหมาะสมได้' },
          en: { title: 'Read and share comments', text: 'Open a record and go to the Comments tab. You can comment without signing in and report inappropriate comments.' } },
        { roles: ['public'], guide: 'login', image: 'login.jpg',
          th: { title: 'เข้าสู่ระบบด้วยบัญชี TU', text: 'นักศึกษาและบุคลากรเข้าสู่ระบบเพื่อใช้งานตามสิทธิ์ของตนเอง เช่น ดูโครงการแลกเปลี่ยน หรือจัดการข้อมูลความร่วมมือ' },
          en: { title: 'Sign in with your TU account', text: 'Students and staff sign in to use the features of their role, such as following exchange programs or managing collaboration records.' } },
        { roles: ['student', 'coordinator', 'staff', 'executive'], guide: 'exchange-read', image: 'student-list.jpg',
          th: { title: 'โครงการแลกเปลี่ยนของคุณ', text: 'เลือก EXCHANGE เพื่อค้นหาโครงการที่เกี่ยวข้อง อ่านวันเริ่ม วันสิ้นสุด สถานะ และเปิดเอกสารที่แชร์ให้ผู้เข้าร่วม' } },
        { roles: ['coordinator', 'staff', 'executive'], guide: 'create-agreement', image: 'agreement-create.jpg',
          th: { title: 'บันทึกคู่ความร่วมมือ ข้อตกลง และกิจกรรม', text: 'เปิด Menu เพื่อเพิ่มคู่ความร่วมมือ ข้อตกลง MoU / MoA กิจกรรม หรือโครงการแลกเปลี่ยน แล้วเชื่อมรายการที่เกี่ยวข้องกันไว้ในฟอร์ม' } },
        { roles: ['coordinator', 'staff', 'executive'], guide: 'upload', image: 'documents.jpg',
          th: { title: 'แนบเอกสารแบบส่วนตัว', text: 'แนบ PDF, DOCX หรือรูปภาพในรายละเอียดงาน และเลือกสิทธิ์อ่านเอง ไฟล์แนบไม่กลายเป็นไฟล์สาธารณะแม้ข้อมูลสรุปของงานจะเป็น Public' } },
        { roles: ['coordinator', 'staff', 'executive'], guide: 'import-forms', image: 'import-preview.jpg',
          th: { title: 'รวม Feedback และนำเข้าแบบฟอร์ม', text: 'อ่าน Comment และ Form Feedback ในที่เดียว นำเข้าคำตอบจาก Google Forms เป็นไฟล์ .xlsx หรือ .csv พร้อมดูตัวอย่างก่อนยืนยัน' } },
        { roles: ['staff', 'executive'], guide: 'overview', image: 'overview-filter.jpg',
          th: { title: 'ภาพรวมความร่วมมือและ Stakeholder', text: 'กดภาพรวมความร่วมมือเพื่อดูสรุปกิจกรรม ข้อตกลง การแลกเปลี่ยน และ Feedback ตามช่วงวันที่ แล้วส่งออกเป็น CSV ได้' } }
    ];
    const FINAL = { image: 'pause.jpg', guide: null,
        th: { title: 'ต้องการวิธีใช้ทีละขั้น', text: 'กดปุ่ม ? คู่มือ มุมขวาบน หรือกด F1 ได้ทุกหน้า และเปิดแนะนำฟีเจอร์ซ้ำได้จากปุ่ม แนะนำฟีเจอร์' },
        en: { title: 'Need step-by-step help?', text: 'Select ? Guide at the top right or press F1 on any page. You can replay this tour from the Feature tour button.' } };
    const COPY = {
        th: { dialog: 'แนะนำฟีเจอร์ CSTUHub', skip: 'ข้าม', back: 'ย้อนกลับ', next: 'ถัดไป', done: 'เริ่มใช้งาน', manual: 'อ่านวิธีใช้ในคู่มือ →', step: (i, n) => `${i} / ${n}`, goto: i => `ไปสไลด์ ${i}`, imageError: 'โหลดภาพไม่ได้ ข้อความยังอ่านได้ตามปกติ' },
        en: { dialog: 'CSTUHub feature tour', skip: 'Skip', back: 'Back', next: 'Next', done: 'Get started', manual: 'Read how in the guide →', step: (i, n) => `${i} / ${n}`, goto: i => `Go to slide ${i}`, imageError: 'Could not load the image. The text is still available.' }
    };

    function roles() {
        const s = window.CstuAuth?.state?.();
        const found = new Set(['public']);
        for (const g of s?.grants || []) if (g.active !== false && RANK.includes(g.role)) found.add(g.role);
        return found;
    }
    function tier(set) { return RANK.find(r => set.has(r)); }
    function slidesFor(set) {
        const signedIn = set.size > 1;
        const list = SLIDES.filter(s => s.roles.some(r => set.has(r)))
            // A signed-in user does not need the sign-in slide.
            .filter(s => !(signedIn && s.guide === 'login'));
        return [...list, FINAL];
    }
    function language(set) {
        // Internal role pages are Thai only, like the manual.
        return set.size === 1 && window.CstuLanguage?.language?.() === 'en' ? 'en' : 'th';
    }
    const storage = {
        get(key) { try { return localStorage.getItem(key); } catch { return null; } },
        set(key, value) { try { localStorage.setItem(key, value); } catch { /* Private mode: the tour simply shows again next time. */ } }
    };
    const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };

    let dialog, index = 0, slides = [], lang = 'th', returnFocus = null, activeTier = 'public';

    function build() {
        if (dialog) return;
        dialog = el('dialog', 'tour-dialog');
        dialog.id = 'cstu-feature-tour';
        dialog.setAttribute('aria-labelledby', 'tour-title');
        dialog.setAttribute('aria-describedby', 'tour-text');
        dialog.innerHTML = `
            <div class="tour-media"><img id="tour-image" alt="" decoding="async"></div>
            <div class="tour-body">
                <p class="tour-count" id="tour-count" aria-live="polite"></p>
                <h2 id="tour-title"></h2>
                <p id="tour-text"></p>
                <button type="button" class="tour-manual" id="tour-manual"></button>
                <div class="tour-dots" id="tour-dots"></div>
                <div class="tour-actions">
                    <button type="button" class="tour-skip" id="tour-skip"></button>
                    <span class="tour-spacer"></span>
                    <button type="button" class="tour-back" id="tour-back"></button>
                    <button type="button" class="tour-next" id="tour-next"></button>
                </div>
            </div>`;
        document.body.append(dialog);
        const $ = id => dialog.querySelector('#' + id);
        $('tour-skip').onclick = () => close();
        $('tour-back').onclick = () => go(index - 1);
        $('tour-next').onclick = () => index === slides.length - 1 ? close() : go(index + 1);
        $('tour-manual').onclick = () => {
            const guide = slides[index].guide;
            close();
            window.CstuManual?.open?.(guide);
        };
        $('tour-image').addEventListener('error', () => { dialog.querySelector('.tour-media').dataset.error = COPY[lang].imageError; });
        $('tour-image').addEventListener('load', () => { delete dialog.querySelector('.tour-media').dataset.error; });
        dialog.addEventListener('keydown', e => {
            if (e.key === 'ArrowRight') { e.preventDefault(); if (index < slides.length - 1) go(index + 1, true); }
            else if (e.key === 'ArrowLeft') { e.preventDefault(); if (index > 0) go(index - 1, true); }
        });
        dialog.addEventListener('cancel', e => { e.preventDefault(); close(); });
        dialog.addEventListener('click', e => { if (e.target === dialog) close(); });
        dialog.addEventListener('close', () => {
            storage.set(STORAGE_PREFIX + activeTier, '1');
            document.documentElement.classList.remove('tour-open');
            if (returnFocus?.isConnected) returnFocus.focus({ preventScroll: true });
        });
    }

    function render(keepFocus) {
        const s = slides[index], copy = COPY[lang], text = s[lang] || s.th;
        const $ = id => dialog.querySelector('#' + id);
        dialog.lang = lang;
        dialog.setAttribute('aria-label', copy.dialog);
        const img = $('tour-image');
        img.src = new URL('../resources/manual/' + s.image, assetBase).href;
        img.alt = text.title;
        $('tour-count').textContent = copy.step(index + 1, slides.length);
        $('tour-title').textContent = text.title;
        $('tour-text').textContent = text.text;
        const manual = $('tour-manual');
        manual.textContent = copy.manual;
        manual.hidden = !s.guide || !window.CstuManual;
        $('tour-skip').textContent = copy.skip;
        $('tour-skip').hidden = index === slides.length - 1;
        $('tour-back').textContent = copy.back;
        $('tour-back').disabled = index === 0;
        $('tour-next').textContent = index === slides.length - 1 ? copy.done : copy.next;
        const dots = $('tour-dots');
        dots.replaceChildren(...slides.map((_, i) => {
            const b = el('button', 'tour-dot');
            b.type = 'button';
            b.setAttribute('aria-label', copy.goto(i + 1));
            if (i === index) b.setAttribute('aria-current', 'step');
            b.onclick = () => go(i, true);
            return b;
        }));
        const media = dialog.querySelector('.tour-media');
        media.classList.remove('tour-enter');
        void media.offsetWidth;
        media.classList.add('tour-enter');
        if (!keepFocus) $('tour-next').focus({ preventScroll: true });
    }

    function go(i, keepFocus = true) {
        if (i < 0 || i >= slides.length) return;
        index = i;
        render(keepFocus);
    }

    function open({ auto = false } = {}) {
        build();
        if (dialog.open) return;
        const set = roles();
        activeTier = tier(set);
        slides = slidesFor(set);
        lang = language(set);
        index = 0;
        returnFocus = auto ? null : document.activeElement;
        document.documentElement.classList.add('tour-open');
        dialog.showModal();
        render(false);
    }
    function close() { if (dialog?.open) dialog.close(); }

    function shouldAutoOpen() {
        // Automated browsers (CI E2E) and other open dialogs must never be blocked by the tour.
        if (navigator.webdriver) return false;
        if (document.querySelector('dialog[open]')) return false;
        if (new URLSearchParams(location.search).has('view')) return false;
        return !storage.get(STORAGE_PREFIX + tier(roles()));
    }
    let autoTimer = 0;
    function scheduleAuto(delay, tries = 3) {
        clearTimeout(autoTimer);
        autoTimer = setTimeout(() => {
            // The staff shell checks the session itself; read its result instead of adding another API call.
            const workShell = document.body.classList.contains('work-home');
            if (workShell && !window.CstuAuth?.state?.()?.user) { if (tries > 1) scheduleAuto(1500, tries - 1); return; }
            if (shouldAutoOpen()) open({ auto: true });
        }, delay);
    }

    document.addEventListener('click', e => {
        const b = e.target.closest?.('.tour-trigger');
        if (!b) return;
        e.preventDefault();
        open();
    });
    window.addEventListener('cstu:language', () => {
        if (!dialog?.open) return;
        const next = language(roles());
        if (next !== lang) { lang = next; render(true); }
    });
    // Wait for the opening animation and the session check, then offer the tour once per role tier.
    window.addEventListener('load', () => scheduleAuto(1800), { once: true });
    window.addEventListener('authchange', () => { if (!dialog?.open) scheduleAuto(900); });

    window.CstuFeatureTour = { open: () => open(), close, slidesFor, tier, STORAGE_PREFIX };
})();
