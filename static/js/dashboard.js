(function () {
    'use strict';
    function el(id) { return document.getElementById(id); }
    function put(id, value) {
        if (el(id).textContent !== value) { el(id).textContent = value; }
    }
    var busy = false, timer, feedback, interval = 5000, version = 0, profiles, columns, selected;
    function request(path, data, done) {
        var xhr = new XMLHttpRequest();
        busy = true;
        xhr.open(data ? 'POST' : 'GET', '/api/' + path, true);
        xhr.timeout = 9000;
        if (data) {
            xhr.setRequestHeader('Content-Type', 'application/json');
            xhr.setRequestHeader('X-CSRF-Token', document.querySelector('meta[name=csrf]').content);
        }
        xhr.onloadend = function () {
            var result;
            busy = false;
            if (xhr.status === 401) { location.reload(); return; }
            try { result = JSON.parse(xhr.responseText); } catch (ignore) {}
            done(xhr.status, result);
        };
        xhr.send(data ? JSON.stringify(data) : null);
    }
    if (el('pair')) {
        var messages = {
            occupied: 'Sessione attiva o richiesta in corso. Per cambiare dispositivo usa Revoca sessioni sul PC.',
            origin: 'Origine non verificata. Apri direttamente in Safari l’indirizzo indicato sul PC.',
            stale_page: 'Il server è stato riavviato. Ricarica la pagina e usa il nuovo PIN.',
            used: 'PIN già usato o revocato. Seleziona Nuovo PIN nell’editor sul PC.',
            expired: 'PIN scaduto. Seleziona Nuovo PIN nell’editor sul PC.',
            incorrect: 'PIN errato. Controlla le 6 cifre nella console del PC.',
            rate_limit: 'Troppi tentativi. Attendi un minuto.'
        };
        var waiting = false, button = el('pair').querySelector('button');
        function checkApproval() {
            if (document.hidden || busy || !waiting) { return; }
            request('session', null, function (status, session) {
                if (session && session.active) { location.reload(); return; }
                if (session && session.code) {
                    put('message', 'Digita ' + session.code + ' nella console del PC e premi Invio entro 60 secondi.');
                    timer = setTimeout(checkApproval, 1500);
                    return;
                }
                waiting = button.disabled = false;
                put('message', status === 200 ?
                    'Richiesta rifiutata, scaduta o cookie assente. Controlla i cookie e genera un nuovo PIN sul PC.' :
                    'Verifica interrotta. Ricarica la pagina.');
            });
        }
        document.addEventListener('visibilitychange', function () {
            clearTimeout(timer);
            if (!document.hidden) { checkApproval(); }
        });
        if (el('pair').getAttribute('data-pending') === '1') {
            waiting = button.disabled = true;
            checkApproval();
        }
        el('pair').onsubmit = function (event) {
            event.preventDefault();
            if (busy || waiting) { return; }
            var input = el('pair').querySelector('input');
            put('message', 'Verifica in corso…');
            request('pair', {pin: input.value}, function (status, data) {
                input.value = '';
                if (status === 202 && data && data.ok) {
                    waiting = button.disabled = true;
                    checkApproval();
                    return;
                }
                put('message', (data && messages[data.error]) ||
                    (status ? 'Associazione non riuscita (HTTP ' + status + '). Ricarica la pagina.' :
                        'PC non raggiungibile. Controlla la rete e ricarica la pagina.'));
            });
        };
        return;
    }
    function notify(message) {
        clearTimeout(feedback);
        put('toast', message);
        feedback = setTimeout(function () { put('toast', ''); }, 1800);
    }
    function icon(node, name) {
        var image = 'url("/static/icons/' + name + '")';
        node.style.backgroundImage = image;
        node.style.webkitMaskImage = image;
    }
    function draw(profile) {
        var box = el('keys'), rows = Math.max(1, Math.ceil(profile.buttons.length / columns));
        selected = profile.id;
        box.textContent = '';
        profiles.forEach(function (item, index) {
            var tab = el('tabs').children[index];
            tab.className = item === profile ? 'active' : '';
            tab.setAttribute('aria-pressed', String(item === profile));
        });
        if (!profile.buttons.length) { box.textContent = 'Profilo vuoto'; }
        profile.buttons.forEach(function (item) {
            var slot = document.createElement('div'), key = document.createElement('button'),
                label = document.createElement('span'), glyph = document.createElement('i');
            slot.className = 'slot';
            slot.style.width = (100 / columns - 0.001) + '%';
            slot.style.height = (100 / rows - 0.001) + '%';
            key.className = 'key';
            key.disabled = !item.enabled;
            key.style.color = item.color;
            key.style.borderColor = 'rgba(' + [1,3,5].map(function (offset) {
                return parseInt(item.color.substr(offset,2),16);
            }).join(',') + ',0.31)';
            icon(glyph, item.icon);
            key.appendChild(glyph);
            label.textContent = item.name;
            key.appendChild(label);
            key.onclick = function () {
                if (busy) { notify('Attendi e riprova'); return; }
                request('action', {id:item.id, version:version}, function (status) {
                    notify(status === 200 ? item.name + '  ✓' : 'Comando non disponibile');
                    if (status === 409) { poll(); }
                });
            };
            slot.appendChild(key);
            box.appendChild(slot);
        });
    }
    function configure(data) {
        var current, theme = data.theme, css = el('theme') || document.createElement('style');
        css.id = 'theme';
        css.textContent = 'body{background:' + theme.background + ';color:' + theme.text +
            '}section,.strip,.key{background-color:' + theme.panel + '}nav .active,h1 b,.cpu{color:' +
            theme.accent + '}.model,.key span{color:' + theme.text + '}';
        document.head.appendChild(css);
        profiles = data.profiles;
        columns = data.columns;
        version = data.version;
        el('tabs').textContent = '';
        profiles.forEach(function (profile) {
            var tab = document.createElement('button'), glyph = document.createElement('i');
            if (selected === profile.id) { current = profile; }
            icon(glyph, (/^(home|developer|multimedia|gaming)$/.test(profile.id) ? profile.id : 'folder') + '.svg');
            tab.appendChild(glyph);
            tab.appendChild(document.createTextNode(profile.name));
            tab.onclick = function () { draw(profile); };
            el('tabs').appendChild(tab);
        });
        draw(current || profiles[0]);
    }
    function stats(s) {
        function val(key, unit) { return s[key] == null ? 'N/D' : s[key] + (unit || ''); }
        ['cpu','gpu','ram'].forEach(function (name) {
            var bar = el(name + 'Bar'), width = (s[name] || 0) + '%';
            put(name, val(name, '%'));
            put(name + 'Temp', val(name + 'Temp', ' °C'));
            if (bar.style.width !== width) { bar.style.width = width; }
        });
        put('cpuName', val('cpuName'));
        put('gpuName', val('gpuName'));
        put('cpuInfo', val('ghz',' GHz'));
        put('gpuInfo', val('watts',' W') + ' · VRAM ' + val('vram') + '/' + val('vramTotal',' GB'));
        put('memory', val('ramUsed') + ' / ' + val('ramTotal',' GB'));
        put('ramInfo', s.ramTotal == null || s.ramUsed == null ? 'N/D' : (s.ramTotal-s.ramUsed).toFixed(1) + ' GB disponibili');
        put('disk', val('diskUsed',' GB') + ' usati   ·   ' + val('diskFree',' GB') + ' liberi');
        put('down','↓ ' + val('down',' KiB/s'));
        put('up','↑ ' + val('up',' KiB/s'));
    }
    function poll() {
        clearTimeout(timer);
        if (document.hidden) { return; }
        if (busy) { timer = setTimeout(poll, 500); return; }
        request('state?v=' + version, null, function (status, data) {
            var online = status === 200 && data;
            put('state', online ? 'Connesso' : 'Offline');
            if (el('state').className !== (online ? 'online' : '')) { el('state').className = online ? 'online' : ''; }
            if (online) {
                interval = data.interval * 1000;
                put('host', data.host);
                if (data.profiles) { configure(data); }
            }
            stats(online ? data.stats : {});
            timer = setTimeout(poll, interval);
        });
    }
    function clock() {
        var now = new Date();
        if (document.hidden) { return; }
        put('clock', now.toTimeString().slice(0,8));
        put('date', now.toLocaleDateString('it-IT',{weekday:'short',day:'numeric',month:'short',year:'numeric'}));
    }
    function resize() { el('deck').style.height = window.innerHeight + 'px'; }
    Array.prototype.forEach.call(document.querySelectorAll('i'), function (node) {
        node.style.webkitMaskImage = node.style.backgroundImage;
    });
    window.addEventListener('resize', resize);
    document.addEventListener('visibilitychange', poll);
    resize(); clock(); setInterval(clock,1000); poll();
}());
