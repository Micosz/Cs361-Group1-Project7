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
page = page.replace('    <script src="assets/role-home.js?v=browse-shortcuts" defer></script>', [
 '    <script src="assets/proposal-avatars.js?v=1" defer></script>',
 '    <script src="assets/proposal-editor.js?v=2" defer></script>',
 '    <script src="assets/proposal-destination.js?v=2" defer></script>',
 '    <script src="assets/proposal-flow.js?v=2" defer></script>',
 '    <script src="assets/proposal-board.js?v=2" defer></script>',
 '    <script src="assets/role-home.js?v=proposal-board-1" defer></script>'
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
 .replace('</head>', '<link rel="stylesheet" href="assets/staff-landing.css?v=dialog-focus-grey">\n<link rel="stylesheet" href="assets/work-desk.css?v=1">\n</head>')
 .replace('assets/role-home.js?v=proposal-board-1','assets/role-home.js?v=staff-desk-3');
fs.writeFileSync('public/work.html', page);
