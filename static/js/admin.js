(function () {
    'use strict';
    var data, state, current = 0, invalid = 0, dirty = false;
    function id(key) { return document.getElementById(key); }
    function node(parent, tag, text) {
        var item = document.createElement(tag);
        if (text) { item.textContent = text; }
        parent.appendChild(item);
        return item;
    }
    function message(text) { id('msg').textContent = text; }
    function button(parent, text, action) {
        var b = node(parent, 'button', text);
        b.onclick = action;
        return b;
    }
    function field(parent, object, key, title, type, choices) {
        var label = node(parent,'label',title), input = node(label, choices ? 'select' : 'input'),
            value = object[key], bad = false;
        if (choices) {
            choices.forEach(function (name) { node(input,'option',name).value = name; });
        } else { input.type = type === 'args' ? 'text' : type || 'text'; }
        if (type === 'checkbox') { input.checked = value; }
        else { input.value = type === 'args' ? JSON.stringify(value || []) : value == null ? '' : value; }
        input.onchange = input.oninput = function () {
            var v = input.value;
            if (key === 'type' && v === object.type) { return; }
            dirty = true;
            if (bad) { invalid--; bad = false; }
            if (type === 'args') {
                try { v = JSON.parse(v); if (!Array.isArray(v)) { throw Error(); } }
                catch (ignore) { bad = true; invalid++; input.style.borderColor = 'red'; return; }
                input.style.borderColor = '';
            }
            if (key === 'path') { delete object.detect; }
            object[key] = type === 'number' ? Number(v) : type === 'checkbox' ? input.checked : v;
            if (key === 'type') {
                ['path','url','args','action','detect'].forEach(function (k) { delete object[k]; });
                if (v === 'media') { object.action = 'play'; }
                render();
            }
            if (key === 'icon') { parent.querySelector('img').src = '/static/icons/' + v; }
        };
        return label;
    }
    function controls(parent, list, index, profile) {
        [-1,1].forEach(function (offset) {
            var to = index + offset;
            button(parent,offset < 0 ? '↑' : '↓',function () {
                list.splice(to,0,list.splice(index,1)[0]);
                if (profile) { current = to; }
                dirty = true; render();
            }).disabled = to < 0 || to >= list.length;
        });
        var remove = button(parent,'Elimina',function () {
            if (confirm('Eliminare ' + list[index].name + '?')) {
                list.splice(index,1);
                if (profile) { current = 0; }
                dirty = true; render();
            }
        });
        remove.className = 'danger';
        remove.disabled = profile && list.length === 1;
    }
    function render() {
        var settings = id('settings'), p = data.profiles[current], profile = id('profile');
        invalid = 0;
        ['profiles','profile','buttons','settings'].forEach(function (key) { id(key).textContent = ''; });
        field(settings,data,'interval','Intervallo (2–300 s)','number');
        field(settings,data,'columns','Colonne (1–6)','number');
        Object.keys(data.theme).forEach(function (key) { field(settings,data.theme,key,key,'color'); });
        data.profiles.forEach(function (item,index) {
            button(id('profiles'),item.name,function () { current = index; render(); }).className = current === index ? 'active' : '';
        });
        button(id('profiles'),'+ Profilo',function () {
            current = data.profiles.push({id:'p'+Date.now(),name:'Nuovo profilo',buttons:[]}) - 1;
            dirty = true; render();
        });
        field(profile,p,'name','Nome profilo');
        controls(profile,data.profiles,current,true);
        p.buttons.forEach(function (b,index) {
            var row = node(id('buttons'),'article');
            node(row,'img').src = '/static/icons/' + b.icon;
            field(row,b,'name','Nome');
            field(row,b,'type','Tipo',null,['application','media','url']);
            field(row,b,'icon','Icona',null,state.icons);
            field(row,b,'color','Colore','color');
            field(row,b,'enabled','Attivo','checkbox');
            controls(row,p.buttons,index,false);
            node(row,'br');
            if (b.type === 'application') {
                field(row,b,'path','Eseguibile (.exe)').className = 'wide';
                field(row,b,'args','Argomenti JSON, es. ["-d","Ubuntu"]','args').className = 'wide';
            } else if (b.type === 'media') {
                field(row,b,'action','Funzione',null,['play','previous','next','volume_up','volume_down','mute','screenshot','lock']);
            } else { field(row,b,'url','URL HTTP o HTTPS').className = 'wide'; }
            if (state.available.indexOf(b.id) < 0) { node(row,'b','Non attivo nella configurazione salvata'); }
        });
        id('restore').disabled = !state.backup;
    }
    function load(op) {
        var xhr = new XMLHttpRequest();
        if (invalid && op === 'save') { message('Correggi gli argomenti evidenziati.'); return; }
        if (op === 'restore' && !confirm('Ripristinare la configurazione precedente?')) { return; }
        if (op === 'revoke' && !confirm('Revocare la sessione, la richiesta in attesa e il PIN?')) { return; }
        xhr.open(op ? 'POST' : 'GET','/admin/config');
        xhr.setRequestHeader('Content-Type','application/json');
        xhr.setRequestHeader('X-CSRF-Token',document.querySelector('meta[name=csrf]').content);
        xhr.onloadend = function () {
            if (xhr.status !== 200) {
                message(xhr.status === 423 ? 'Sessione attiva o richiesta in corso. Usa prima Revoca sessioni.' : xhr.status === 409 ? 'Versione cambiata. Ricarica la pagina.' : 'Operazione fallita. Controlla campi, percorsi e disponibilità del server.');
            } else if (op === 'pin' || op === 'revoke') {
                message(op === 'pin' ? 'Leggi il PIN nella console del PC.' : 'Sessioni revocate.');
            } else {
                state = JSON.parse(xhr.responseText);
                data = state.data; current = Math.min(current,data.profiles.length-1);
                dirty = false;
                render(); message(state.error || (op ? 'Configurazione aggiornata.' : 'Le modifiche si applicano al salvataggio.'));
            }
        };
        xhr.send(op ? JSON.stringify({op:op,version:state.version,data:op === 'save' ? data : null}) : null);
    }
    id('add').onclick = function () {
        data.profiles[current].buttons.push({id:'b'+Date.now(),name:'Nuovo pulsante',type:'application',
            icon:'terminal.svg',color:'#00e5ff',enabled:true,path:'',args:[]});
        dirty = true; render();
    };
    ['pin','revoke','save','restore'].forEach(function (key) { id(key).onclick = function () { if (state) { load(key); } }; });
    window.onbeforeunload = function () { if (dirty) { return 'Modifiche non salvate'; } };
    load();
}());
