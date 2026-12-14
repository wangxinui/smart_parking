function getCookie(name) {
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let c of cookies) {
      const key = c.trim();
      if (key.indexOf(name + '=') === 0) {
        return decodeURIComponent(key.substring(name.length + 1));
      }
    }
  }
  return null;
}

// 统一 Ajax POST：data 为 FormData 或普通对象，自动带 CSRF
async function apiPost(url, data) {
  let fd;
  if (data instanceof FormData) {
    fd = data;
  } else {
    fd = new FormData();
    for (const k in data) {
      if (data[k] !== undefined && data[k] !== null) fd.append(k, data[k]);
    }
  }
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'X-CSRFToken': getCookie('csrftoken') || '' },
    body: fd,
  });
  return resp.json();
}

// 在表单对应输入框下方展示字段级错误
function showFormErrors(form, errors) {
  form.querySelectorAll('.invalid-feedback').forEach(e => e.remove());
  form.querySelectorAll('.is-invalid').forEach(e => e.classList.remove('is-invalid'));
  if (!errors) return;
  for (const field in errors) {
    const input = form.querySelector(`[name="${field}"]`);
    if (input) {
      input.classList.add('is-invalid');
      const div = document.createElement('div');
      div.className = 'invalid-feedback';
      div.textContent = Array.isArray(errors[field]) ? errors[field].join('，') : errors[field];
      const wrapper = input.closest('.mb-3') || input.parentNode;
      wrapper.appendChild(div);
    }
  }
}

// 局部刷新指定容器（通过重新拉取当前页面并替换对应区块）
async function refreshPart(url, containerId) {
  try {
    const resp = await fetch(url);
    const html = await resp.text();
    const doc = new DOMParser().parseFromString(html, 'text/html');
    const next = doc.getElementById(containerId);
    if (next) {
      document.getElementById(containerId).innerHTML = next.innerHTML;
      return;
    }
  } catch (e) { /* fallthrough */ }
  location.reload();
}
