async function loadMapping() {
  const status = document.getElementById('status');
  try {
    const res = await fetch('/mapping');
    const data = await res.json();
    window._mapping = data;
    renderTable(data.mappings || []);
    status.textContent = 'Mapeo cargado. Edita y guarda.';
  } catch (err) {
    status.textContent = 'Error cargando mapeo: ' + err;
  }
}

function renderTable(mappings) {
  const tbody = document.querySelector('#mapping-table tbody');
  tbody.innerHTML = '';
  mappings.forEach((m, i) => {
    const tr = document.createElement('tr');
    tr.dataset.index = i;

    const tdIndex = document.createElement('td'); tdIndex.textContent = i+1; tr.appendChild(tdIndex);
    const tdSheet = document.createElement('td'); tdSheet.textContent = m.sheet || '-'; tr.appendChild(tdSheet);

    const tdLabel = document.createElement('td'); tdLabel.contentEditable = true; tdLabel.textContent = m.label || (m.type ? m.type : ''); tr.appendChild(tdLabel);
    const tdLabelCoord = document.createElement('td'); tdLabelCoord.textContent = m.label_coord || '-'; tr.appendChild(tdLabelCoord);

    const tdTarget = document.createElement('td'); tdTarget.contentEditable = true; tdTarget.textContent = m.target_coord || (m.row_of_table ? ('r:'+m.row_of_table) : ''); tr.appendChild(tdTarget);
    const tdDir = document.createElement('td'); tdDir.contentEditable = true; tdDir.textContent = m.target_direction || (m.type || ''); tr.appendChild(tdDir);

    const tdSample = document.createElement('td'); tdSample.contentEditable = true; tdSample.textContent = m.sample_target_value || ''; tr.appendChild(tdSample);

    const tdType = document.createElement('td'); tdType.textContent = m.type ? m.type : 'cell'; tr.appendChild(tdType);

    const tdApproved = document.createElement('td');
    const chk = document.createElement('input'); chk.type = 'checkbox'; chk.checked = !!m._approved; tdApproved.appendChild(chk); tr.appendChild(tdApproved);

    tbody.appendChild(tr);
  });
  document.getElementById('raw').textContent = JSON.stringify(window._mapping, null, 2);
}

async function saveMapping() {
  // rebuild mappings from table
  const rows = document.querySelectorAll('#mapping-table tbody tr');
  const newMappings = [];
  rows.forEach(r => {
    const i = parseInt(r.dataset.index, 10);
    const original = (window._mapping.mappings && window._mapping.mappings[i]) || {};
    const cells = r.querySelectorAll('td');
    const updated = Object.assign({}, original);
    updated.sheet = cells[1].textContent.trim();
    updated.label = cells[2].textContent.trim();
    updated.label_coord = cells[3].textContent.trim();
    updated.target_coord = cells[4].textContent.trim();
    updated.target_direction = cells[5].textContent.trim();
    updated.sample_target_value = cells[6].textContent.trim();
    updated._approved = cells[8].querySelector('input').checked;
    newMappings.push(updated);
  });
  const payload = {file: window._mapping.file, mappings: newMappings};
  const res = await fetch('/mapping', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
  const result = await res.json();
  if (result.saved) {
    alert('Mapeo guardado.');
    window._mapping = payload;
    document.getElementById('raw').textContent = JSON.stringify(window._mapping, null, 2);
  } else {
    alert('Error al guardar: ' + JSON.stringify(result));
  }
}

function downloadJSON() {
  const data = JSON.stringify(window._mapping, null, 2);
  const blob = new Blob([data], {type: 'application/json'});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a'); a.href = url; a.download = 'candidate_mapping_PROYECTOS_ELECTROMECANICOS-edited.json'; document.body.appendChild(a); a.click(); a.remove();
}

document.getElementById('saveBtn').addEventListener('click', saveMapping);
document.getElementById('downloadBtn').addEventListener('click', downloadJSON);

loadMapping();