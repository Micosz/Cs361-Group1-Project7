const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync('public/assets/feature-tour.js', 'utf8');
const manualData = JSON.parse(fs.readFileSync('public/assets/manual-data.json', 'utf8'));

function loadTour({ webdriver = false } = {}) {
    const listeners = {};
    const window = {
        addEventListener: (type, fn) => { (listeners[type] ||= []).push(fn); },
        CstuAuth: null
    };
    window.parent = window;
    const context = {
        window,
        document: {
            currentScript: { src: 'https://example.test/assets/feature-tour.js' },
            addEventListener() {},
            querySelector: () => null,
            body: { classList: { contains: () => false } }
        },
        navigator: { webdriver },
        location: { search: '' },
        localStorage: { getItem: () => null, setItem() {} },
        URL, URLSearchParams, setTimeout: () => 0, clearTimeout() {}
    };
    vm.runInNewContext(source, context);
    return { tour: window.CstuFeatureTour, listeners };
}

test('public visitors get the public slides and the help slide, sign-in included', () => {
    const { tour } = loadTour();
    const slides = tour.slidesFor(new Set(['public']));
    assert.deepEqual([...slides.map(s => s.guide)], ['browse', 'search', 'public-comment', 'login', null]);
    for (const slide of slides) assert.ok(slide.en, 'public slides must have English copy');
});

test('signed-in staff skip the sign-in slide and see workspace and overview slides', () => {
    const { tour } = loadTour();
    const guides = tour.slidesFor(new Set(['public', 'staff'])).map(s => s.guide);
    assert.ok(!guides.includes('login'));
    for (const id of ['exchange-read', 'create-agreement', 'upload', 'import-forms', 'overview']) assert.ok(guides.includes(id), id);
});

test('students do not see staff-only slides', () => {
    const { tour } = loadTour();
    const guides = tour.slidesFor(new Set(['public', 'student'])).map(s => s.guide);
    assert.ok(guides.includes('exchange-read'));
    for (const id of ['create-agreement', 'upload', 'import-forms', 'overview']) assert.ok(!guides.includes(id), id);
});

test('the highest role decides which tour was seen', () => {
    const { tour } = loadTour();
    assert.equal(tour.tier(new Set(['public'])), 'public');
    assert.equal(tour.tier(new Set(['public', 'student', 'staff'])), 'staff');
    assert.equal(tour.tier(new Set(['public', 'coordinator', 'executive'])), 'executive');
});

test('every slide links to a manual guide that exists for its roles and uses an existing screenshot', () => {
    const { tour } = loadTour();
    const all = tour.slidesFor(new Set(['public', 'student', 'coordinator', 'staff', 'executive']));
    for (const slide of all) {
        assert.ok(fs.existsSync(`public/resources/manual/${slide.image}`), slide.image);
        if (!slide.guide) continue;
        const guide = manualData.guides.find(g => g.id === slide.guide);
        assert.ok(guide, slide.guide);
    }
});

test('the tour is wired into the header and the manual can open a requested guide', () => {
    const page = fs.readFileSync('public/index.html', 'utf8');
    assert.match(page, /class="tour-trigger"[^>]*aria-haspopup="dialog"/);
    assert.match(page, /assets\/feature-tour\.js\?v=/);
    assert.ok(page.indexOf('feature-tour.js') > page.indexOf('manual.js'), 'tour loads after the manual');
    const manual = fs.readFileSync('public/assets/manual.js', 'utf8');
    assert.match(manual, /open\(source, requested=null\)/);
    assert.match(manual, /CstuManual=\{open:\(guide\)=>/);
});

test('the tour never calls the API or reads session data over the network', () => {
    assert.doesNotMatch(source, /fetch\(|XMLHttpRequest|\.refresh\(|\/api\//);
});
