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

test('signed-in staff on the public page skip sign-in and see only the public-side slides', () => {
    const { tour } = loadTour();
    const guides = [...tour.slidesFor(new Set(['public', 'staff']), 'public').map(s => s.guide)];
    assert.deepEqual(guides, ['browse', 'search', 'public-comment', 'exchange-read', null]);
});

test('students do not see staff-only slides on either page', () => {
    const { tour } = loadTour();
    const set = new Set(['public', 'student']);
    assert.ok(tour.slidesFor(set, 'public').some(s => s.guide === 'exchange-read'));
    // A student has no work-page slides, so the work page falls back to the public-side tour.
    assert.deepEqual([...tour.slidesFor(set, 'work').map(s => s.guide)], [...tour.slidesFor(set, 'public').map(s => s.guide)]);
});

test('the work page has its own Thai tour per role, without public-board slides', () => {
    const { tour } = loadTour();
    const work = roles => [...tour.slidesFor(new Set(['public', ...roles]), 'work').map(s => s.guide)];
    const executive = work(['executive']);
    assert.deepEqual(executive, [null, 'create-agreement', 'edit-partner', 'create-exchange', 'upload', 'feedback-inbox', 'overview', 'roles', null]);
    for (const id of ['browse', 'search', 'public-comment', 'login']) assert.ok(!executive.includes(id), id);
    assert.ok(work(['staff']).includes('overview') && !work(['staff']).includes('roles'));
    assert.ok(!work(['coordinator']).includes('overview'));
    for (const slide of tour.slidesFor(new Set(['public', 'executive']), 'work')) assert.ok(slide.th?.title, 'Thai copy');
});

test('the work and public tours are remembered separately', () => {
    const { tour } = loadTour();
    const set = new Set(['public', 'executive']);
    assert.equal(tour.storageKey(set, 'public'), tour.STORAGE_PREFIX + 'executive');
    assert.equal(tour.storageKey(set, 'work'), tour.STORAGE_PREFIX + 'work:executive');
});

test('the highest role decides which tour was seen', () => {
    const { tour } = loadTour();
    assert.equal(tour.tier(new Set(['public'])), 'public');
    assert.equal(tour.tier(new Set(['public', 'student', 'staff'])), 'staff');
    assert.equal(tour.tier(new Set(['public', 'coordinator', 'executive'])), 'executive');
});

test('every slide links to a manual guide that exists for its roles and uses an existing screenshot', () => {
    const { tour } = loadTour();
    const set = new Set(['public', 'student', 'coordinator', 'staff', 'executive']);
    for (const slide of [...tour.slidesFor(set, 'public'), ...tour.slidesFor(set, 'work')]) {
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
