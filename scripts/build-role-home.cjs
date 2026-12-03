/* Generate the staff shell from the shared record page to avoid two copies of forms. */
const fs = require('node:fs');
let page = fs.readFileSync('public/index.html', 'utf8');
page = page.replace('<title data-ui>กระดานข้อมูล | CSTUHub</title>', '<title>หน้าทำงาน | CSTUHub</title>')
 .replace(/    <script src="assets\/public-(english|language)\.js(?:\?[^"]*)?" defer><\/script>\n/g, '')
 .replace(/    <link rel="stylesheet" href="assets\/public-language\.css(?:\?[^"]*)?">\n/, '')
 .replaceAll(' data-ui', '')
 .replace('<body>', '<body class="work-home work-checking">')
 .replace(/    <div class="hero-scroll">[\s\S]*?(?=    <div class="board-scene">)/, '')
 .replace(/    <script src="assets\/(opening|constellation|header-motion)\.js[^>]*><\/script>\n/g, '')
 .replace('</head>', '<link rel="stylesheet" href="assets/work-home.css?v=proposal-workflow-2">\n</head>');
// Match any cache version so bumping role-home.js in index.html cannot silently drop
// the proposal scripts from work.html; the work copy keeps the same version plus "-work".
const roleHome = /    <script src="assets\/role-home\.js(?:\?v=([^"]*))?" defer><\/script>/;
const roleHomeVersion = (page.match(roleHome) || [])[1];
if (roleHomeVersion === undefined) throw new Error('build-role-home: role-home.js script tag not found in public/index.html');
page = page.replace(roleHome, [
 '    <script src="assets/proposal-avatars.js?v=1" defer></script>',
 '    <script src="assets/proposal-editor.js?v=2" defer></script>',
 '    <script src="assets/proposal-destination.js?v=2" defer></script>',
 '    <script src="assets/proposal-flow.js?v=2" defer></script>',
 '    <script src="assets/proposal-board.js?v=2" defer></script>',
 `    <script src="assets/role-home.js?v=${roleHomeVersion}-work" defer></script>`
].join('\n'));
page = page.replace('assets/records.js?v=role-home-1','assets/records.js?v=proposal-board-1');
const shell = fs.readFileSync('public/partials/work-home.html', 'utf8');
page = page.replace('    <div class="board-scene">', shell + '\n    <div class="board-scene">')
 .replace('href="/"', 'href="work.html"')
 .replace('href="index.html"', 'href="work.html"');
// Register pagereveal before first paint without blocking the work shell on a script request.
const shortcuts = fs.readFileSync('public/assets/staff-shortcuts.js','utf8');
page = page.replace('</title>', tag => `${tag}
    <style>@media (prefers-reduced-motion: no-preference) { @supports selector(:active-view-transition-type(staff-shortcut)) { @view-transition { navigation: auto; types: staff-shortcut; } } }</style>
    <script>
${shortcuts}    </script>`)
 .replace('</head>', '<link rel="stylesheet" href="assets/staff-landing.css?v=dialog-focus-grey">\n<link rel="stylesheet" href="assets/work-desk.css?v=1">\n</head>');
if (!page.includes('assets/proposal-board.js')) throw new Error('build-role-home: proposal scripts were not injected into work.html');
fs.writeFileSync('public/work.html', page);
