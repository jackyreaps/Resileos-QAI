/* Demo hub chips, .rslz export, live learn controls, and the command palette. */
(function () {
    var STARTERS = [
        'Where is the company Alice works at located?',
        'What is the capital of France?',
        'What is the boiling point of unobtainium?'
    ];

    function apiUrl() { return '/api/session/v1'; }
    function hubId() {
        try { return localStorage.getItem('resileos_hub_id') || 'anon'; }
        catch (err) { return 'anon'; }
    }
    function headers(json) {
        var out = {};
        if (json) out['Content-Type'] = 'application/json';
        var csrf = '';
        try {
            var meta = document.querySelector('meta[name="csrf-token"]');
            csrf = (meta && meta.content) || '';
        } catch (err) { csrf = ''; }
        if (window.csrfToken) csrf = window.csrfToken;
        if (typeof csrfToken !== 'undefined' && csrfToken) csrf = csrfToken;
        if (csrf) out['X-CSRF-Token'] = csrf;
        return out;
    }
    function note(text) {
        var el = document.getElementById('history-note');
        if (el) el.textContent = text;
    }
    function isStarter(text) {
        var want = String(text || '').trim().toLowerCase();
        return STARTERS.some(function (row) { return row.toLowerCase() === want; });
    }
    function downloadBlob(blob, name) {
        var url = URL.createObjectURL(blob);
        var link = document.createElement('a');
        link.href = url;
        link.download = name;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
    }
    async function exportDemo() {
        try {
            var response = await fetch(apiUrl() + '/demo/export', { headers: headers(false), credentials: 'same-origin' });
            if (!response.ok) {
                note('The backend is temporarily unavailable. Try again in a moment.');
                return;
            }
            downloadBlob(await response.blob(), 'demo.rslz');
            note('Demo snapshot saved as demo.rslz.');
        } catch (err) {
            note('The backend is temporarily unavailable. Try again in a moment.');
        }
    }
    function optimisticLearn(bubble, text) {
        if (!bubble) return;
        var low = String(text || '').toLowerCase();
        if (!/^(remember|learn)\b/.test(low) && low.indexOf('remember that') === -1 && !/\bi prefer\b/.test(low)) return;
        var pill = document.createElement('span');
        pill.className = 'chip needs-confirm';
        pill.dataset.optimistic = '1';
        pill.textContent = 'Saving…';
        bubble.appendChild(pill);
    }
    function paintLearnControls(bubble, data) {
        if (!bubble) return;
        var pending = bubble.querySelector('[data-optimistic="1"]');
        if (pending) pending.remove();
        var feedback = (data && data.learn_feedback) || (data && data.assist && data.assist.learn_feedback);
        if (!feedback) return;
        var row = document.createElement('div');
        row.className = 'fact-actions';
        function add(label, fn) {
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'toolbar-btn';
            btn.textContent = label;
            btn.addEventListener('click', fn);
            row.appendChild(btn);
        }
        if (feedback.undo) add('Undo', function () { forget(feedback, bubble); });
        if (feedback.needs_confirmation) {
            add('Confirm', function () { confirmFact(feedback, bubble); });
            add('Edit', function () { editFact(feedback, bubble); });
            add('Forget', function () { forget(feedback, bubble); });
        } else if (feedback.wrote) {
            add('Edit', function () { editFact(feedback, bubble); });
            add('Forget', function () { forget(feedback, bubble); });
        }
        if (row.childNodes.length) bubble.appendChild(row);
    }
    async function confirmFact(feedback, bubble) {
        try {
            var response = await fetch(apiUrl() + '/memory/confirm', {
                method: 'POST',
                credentials: 'same-origin',
                headers: headers(true),
                body: JSON.stringify({
                    hub_id: feedback.hub_id || hubId(),
                    relation: feedback.relation,
                    obj: feedback.obj
                })
            });
            note(response.ok ? 'Saved after you confirmed.' : 'Could not save that yet.');
            if (response.ok && bubble) {
                var pill = bubble.querySelector('.chip.needs-confirm');
                if (pill) { pill.className = 'chip learned'; pill.textContent = '+ Learned (Verified)'; }
            }
        } catch (err) {
            note('The backend is temporarily unavailable. Try again in a moment.');
        }
    }
    async function editFact(feedback, bubble) {
        var next = window.prompt('Edit this saved fact', feedback.obj || '');
        if (next == null) return;
        next = String(next).trim();
        if (!next) return;
        try {
            var response = await fetch(apiUrl() + '/memory', {
                method: 'PUT',
                credentials: 'same-origin',
                headers: headers(true),
                body: JSON.stringify({
                    hub_id: feedback.hub_id || hubId(),
                    relation: feedback.relation,
                    obj: feedback.obj,
                    new_obj: next
                })
            });
            note(response.ok ? 'Updated the saved fact.' : 'Could not edit that fact.');
            if (response.ok) feedback.obj = next;
        } catch (err) {
            note('The backend is temporarily unavailable. Try again in a moment.');
        }
    }
    async function forget(feedback, bubble) {
        var params = new URLSearchParams({
            hub_id: feedback.hub_id || hubId(),
            relation: feedback.relation || '',
            obj: feedback.obj || ''
        });
        try {
            var response = await fetch(apiUrl() + '/memory?' + params.toString(), {
                method: 'DELETE',
                credentials: 'same-origin',
                headers: headers(false)
            });
            note(response.ok ? 'Forgot that fact.' : 'Could not undo that fact.');
            if (response.ok && bubble) {
                var actions = bubble.querySelector('.fact-actions');
                if (actions) actions.remove();
            }
        } catch (err) {
            note('The backend is temporarily unavailable. Try again in a moment.');
        }
    }
    async function inspectMemory() {
        try {
            var response = await fetch(apiUrl() + '/memory?hub_id=' + encodeURIComponent(hubId()), {
                credentials: 'same-origin',
                headers: headers(false)
            });
            var data = await response.json().catch(function () { return {}; });
            if (!response.ok) {
                note('Could not inspect saved memory.');
                return;
            }
            var triples = data.triples || [];
            if (!triples.length) {
                note('No saved facts in this session yet.');
                return;
            }
            var conflicts = {};
            triples.forEach(function (row) {
                var key = (row.subject || '') + ' ' + (row.relation || '');
                conflicts[key] = (conflicts[key] || 0) + 1;
            });
            var clash = Object.keys(conflicts).filter(function (key) { return conflicts[key] > 1; });
            note(triples.length + ' saved fact' + (triples.length === 1 ? '' : 's')
                + (clash.length ? '. Conflicting entries: ' + clash.join(', ') : '.'));
        } catch (err) {
            note('The backend is temporarily unavailable. Try again in a moment.');
        }
    }
    function clearSession() {
        try {
            Object.keys(localStorage).forEach(function (key) {
                if (key.indexOf('resileos_chat') === 0 || key.indexOf('resileos_chats_') === 0) localStorage.removeItem(key);
            });
        } catch (err) { /* ignore */ }
        note('Cleared this browser session.');
        location.reload();
    }
    function paletteItems() {
        return [
            { id: 'export-demo', label: 'Export Demo .rslz', run: exportDemo },
            { id: 'export-memory', label: 'Export Memory (.rslz)', run: function () {
                var btn = document.getElementById('btn-export-memory') || document.getElementById('btn-save-memory');
                if (btn) btn.click();
            } },
            { id: 'load-memory', label: 'Load Memory', run: function () {
                var btn = document.getElementById('btn-load-memory') || document.getElementById('btn-restore-memory');
                if (btn) btn.click();
            } },
            { id: 'inspect', label: 'Inspect saved memory and conflicts', run: inspectMemory },
            { id: 'clear', label: 'Clear session state', run: clearSession }
        ];
    }
    function openPalette() {
        var root = document.getElementById('cmdk');
        var input = document.getElementById('cmdk-input');
        if (!root || !input) return;
        root.hidden = false;
        input.value = '';
        renderPalette('');
        input.focus();
    }
    function closePalette() {
        var root = document.getElementById('cmdk');
        if (root) root.hidden = true;
    }
    function renderPalette(query) {
        var list = document.getElementById('cmdk-list');
        if (!list) return;
        var q = String(query || '').toLowerCase();
        list.replaceChildren();
        paletteItems().filter(function (item) {
            return !q || item.label.toLowerCase().indexOf(q) !== -1;
        }).forEach(function (item, index) {
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'cmdk-item';
            btn.textContent = item.label;
            if (index === 0) btn.setAttribute('aria-selected', 'true');
            btn.addEventListener('click', function () {
                closePalette();
                item.run();
            });
            list.appendChild(btn);
        });
    }
    document.addEventListener('keydown', function (event) {
        var key = String(event.key || '').toLowerCase();
        if ((event.metaKey || event.ctrlKey) && key === 'k') {
            event.preventDefault();
            var root = document.getElementById('cmdk');
            if (root && !root.hidden) closePalette();
            else openPalette();
        } else if (key === 'escape') {
            closePalette();
        }
    });
    var cmdkInput = document.getElementById('cmdk-input');
    if (cmdkInput) {
        cmdkInput.addEventListener('input', function () { renderPalette(cmdkInput.value); });
        cmdkInput.addEventListener('keydown', function (event) {
            if (event.key === 'Enter') {
                var first = document.querySelector('#cmdk-list .cmdk-item');
                if (first) first.click();
            }
        });
    }
    var cmdk = document.getElementById('cmdk');
    if (cmdk) cmdk.addEventListener('click', function (event) {
        if (event.target === cmdk) closePalette();
    });

    window.ResileosDemo = {
        isStarter: isStarter,
        exportDemo: exportDemo,
        optimisticLearn: optimisticLearn,
        paintLearnControls: paintLearnControls,
        openPalette: openPalette
    };
})();
