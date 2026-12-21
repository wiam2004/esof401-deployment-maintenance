const STATUS_LABELS = {
  pending: "Not started",
  in_progress: "In progress",
  completed: "Completed",
};
const DAY_MS = 24 * 60 * 60 * 1000;
const find = (id) => document.getElementById(id);

let assignments = [];
let editingId = null;
let removingId = null;
let changedId = null;
let toastTimer;

function create(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function startOfToday() {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}

function toIsoDate(date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

function daysUntil(isoDate) {
  return Math.round((new Date(`${isoDate}T00:00:00`) - startOfToday()) / DAY_MS);
}

function describeDays(days) {
  if (days === 0) return "Due today";
  if (days === 1) return "Due tomorrow";
  if (days === -1) return "1 day late";
  return days < 0 ? `${-days} days late` : `In ${days} days`;
}

function countText(count) {
  return `${count} ${count === 1 ? "assignment" : "assignments"}`;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      ...options,
      headers: options.body ? { "Content-Type": "application/json" } : {},
    });
  } catch {
    throw new Error("The application cannot be reached. Check that it is running, then try again.");
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (response.ok) return data;
  if (Array.isArray(data.detail)) {
    const fields = data.detail.map((error) => error.loc.at(-1).replace("_", " "));
    throw new Error(`Check these fields: ${fields.join(", ")}.`);
  }
  throw new Error(data.detail || "The application returned an error. Try again.");
}

function showToast(message, isProblem = false) {
  const toast = find("toast");
  toast.textContent = message;
  toast.className = `toast visible${isProblem ? " problem" : ""}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("visible"), 4500);
}

function renderSummary() {
  const open = assignments.filter((item) => item.status !== "completed");
  const late = open.filter((item) => daysUntil(item.due_date) < 0).length;
  const week = open.filter((item) => {
    const days = daysUntil(item.due_date);
    return days >= 0 && days < 7;
  }).length;

  let text = `${countText(week)} due in the next 7 days`;
  if (late) text += `, ${late} late`;
  if (!week && !late) text = open.length ? "Nothing due in the next 7 days" : "Everything is done";
  if (!assignments.length) text = "No assignments yet";
  find("summary").textContent = text;
}

function renderDays() {
  const today = startOfToday();
  const days = Array.from({ length: 14 }, (_, index) => {
    const date = new Date(today.getFullYear(), today.getMonth(), today.getDate() + index);
    const day = create("li", "day");
    if (index === 0) day.classList.add("today");
    if ([0, 6].includes(date.getDay())) day.classList.add("weekend");
    const name = index === 0 ? "Today" : date.toLocaleDateString("en-GB", { weekday: "short" });
    day.append(create("span", "day-name", name), create("span", "day-number", date.getDate()));

    const due = assignments.filter((item) => item.due_date === toIsoDate(date));
    due.slice(0, 3).forEach((item) => {
      const pin = create("button", `pin ${item.status}`, item.title);
      pin.type = "button";
      pin.title = `${item.title}, ${item.course}`;
      pin.setAttribute("aria-label", `Edit ${item.title}, ${STATUS_LABELS[item.status]}`);
      pin.addEventListener("click", () => openEditor(item));
      day.append(pin);
    });
    if (due.length > 3) day.append(create("span", "more", `+${due.length - 3} more`));
    return day;
  });
  find("days").replaceChildren(...days);
}

function renderCourses() {
  const filter = find("course-filter");
  const selected = filter.value;
  const courses = [...new Set(assignments.map((item) => item.course))].sort();
  filter.replaceChildren(new Option("All courses", ""), ...courses.map((course) => new Option(course)));
  filter.value = courses.includes(selected) ? selected : "";
  find("courses").replaceChildren(...courses.map((course) => new Option(course)));
}

function buildRow(item) {
  const row = create("li", "row");
  if (item.id === changedId) row.classList.add("just-changed");

  const due = create("div", "due");
  const date = new Date(`${item.due_date}T00:00:00`);
  const options = { day: "numeric", month: "short" };
  if (date.getFullYear() !== new Date().getFullYear()) options.year = "numeric";
  due.append(create("strong", "", date.toLocaleDateString("en-GB", options)));
  if (item.status !== "completed") due.append(create("span", "", describeDays(daysUntil(item.due_date))));

  const details = create("div", "details");
  const name = create("p", "name");
  name.append(create("span", `mark ${item.status}`, item.title));
  details.append(name, create("p", "course", item.course));
  if (item.description) details.append(create("p", "notes", item.description));

  const status = create("select");
  status.setAttribute("aria-label", `Status of ${item.title}`);
  Object.entries(STATUS_LABELS).forEach(([value, label]) => status.append(new Option(label, value)));
  status.value = item.status;
  status.addEventListener("change", () => changeStatus(item, status));

  const actions = create("div", "row-actions");
  const edit = create("button", "link", "Edit");
  const remove = create("button", "link", "Delete");
  edit.type = remove.type = "button";
  edit.setAttribute("aria-label", `Edit ${item.title}`);
  remove.setAttribute("aria-label", `Delete ${item.title}`);
  edit.addEventListener("click", () => openEditor(item));
  remove.addEventListener("click", () => openRemover(item));
  actions.append(edit, remove);

  row.append(due, details, status, actions);
  return row;
}

function buildEmpty(title, text, buttonLabel, action) {
  const empty = create("div", "empty");
  const button = create("button", "button", buttonLabel);
  button.type = "button";
  button.addEventListener("click", action);
  empty.append(create("h3", "", title), create("p", "", text), button);
  return empty;
}

function renderGroups() {
  const text = find("search").value.trim().toLowerCase();
  const course = find("course-filter").value;
  const status = find("status-filter").value;
  const visible = assignments.filter((item) =>
    (!course || item.course === course) &&
    (!status || item.status === status) &&
    `${item.title} ${item.course} ${item.description}`.toLowerCase().includes(text));

  if (!assignments.length) {
    find("groups").replaceChildren(buildEmpty(
      "Start with your nearest deadline",
      "Add an assignment and it will appear in the calendar above on its due date.",
      "Add assignment", () => openEditor()));
    return;
  }
  if (!visible.length) {
    find("groups").replaceChildren(buildEmpty(
      "No matching assignments", "Try another word, or show everything again.",
      "Clear filters", clearFilters));
    return;
  }

  const open = visible.filter((item) => item.status !== "completed");
  const groups = [
    ["Late", "overdue", open.filter((item) => daysUntil(item.due_date) < 0)],
    ["Next 7 days", "", open.filter((item) => daysUntil(item.due_date) >= 0 && daysUntil(item.due_date) < 7)],
    ["Later", "", open.filter((item) => daysUntil(item.due_date) >= 7)],
    ["Completed", "", visible.filter((item) => item.status === "completed")],
  ];
  find("groups").replaceChildren(...groups.filter(([, , items]) => items.length).map(([title, className, items]) => {
    const group = create("section", `group ${className}`);
    const list = create("ul");
    list.append(...items.map(buildRow));
    group.append(create("h3", "", title), list);
    return group;
  }));
}

function render() {
  renderSummary();
  renderDays();
  renderCourses();
  renderGroups();
  changedId = null;
}

function clearFilters() {
  find("search").value = "";
  find("course-filter").value = "";
  find("status-filter").value = "";
  renderGroups();
}

async function load() {
  try {
    assignments = await request("/assignments");
    render();
  } catch (error) {
    find("summary").textContent = "Assignments could not be loaded";
    find("groups").replaceChildren(buildEmpty("No connection", error.message, "Try again", load));
  }
}

async function changeStatus(item, control) {
  control.disabled = true;
  try {
    await request(`/assignments/${item.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: control.value }),
    });
    changedId = item.id;
    showToast(`${item.title}: ${STATUS_LABELS[control.value].toLowerCase()}`);
  } catch (error) {
    showToast(error.message, true);
  }
  await load();
}

function openEditor(item) {
  const form = find("editor-form");
  form.reset();
  editingId = item ? item.id : null;
  const label = item ? "Save changes" : "Add assignment";
  find("editor-title").textContent = item ? "Edit assignment" : "Add assignment";
  find("editor-submit").textContent = label;
  find("editor-error").textContent = "";
  if (item) {
    ["title", "course", "due_date", "description", "status"].forEach((field) => {
      form.elements[field].value = item[field];
    });
  } else {
    form.elements.due_date.value = toIsoDate(startOfToday());
  }
  find("editor").showModal();
}

async function saveEditor(event) {
  event.preventDefault();
  const button = find("editor-submit");
  const body = JSON.stringify(Object.fromEntries(new FormData(event.target)));
  button.disabled = true;
  try {
    const saved = editingId === null
      ? await request("/assignments", { method: "POST", body })
      : await request(`/assignments/${editingId}`, { method: "PATCH", body });
    changedId = saved.id;
    find("editor").close();
    showToast(editingId === null ? "Assignment added" : "Changes saved");
    await load();
  } catch (error) {
    find("editor-error").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

function openRemover(item) {
  removingId = item.id;
  find("remover-text").textContent = `"${item.title}" will be removed permanently.`;
  find("remover").showModal();
}

async function confirmRemove() {
  try {
    await request(`/assignments/${removingId}`, { method: "DELETE" });
    showToast("Assignment deleted");
  } catch (error) {
    showToast(error.message, true);
  }
  find("remover").close();
  await load();
}

const grafana = `${location.protocol}//${location.hostname}:3000/d`;
find("dashboard-link").href = `${grafana}/assignment-tracker`;
find("logs-link").href = `${grafana}/application-logs`;
find("new-button").addEventListener("click", () => openEditor());
find("editor-form").addEventListener("submit", saveEditor);
find("remover-submit").addEventListener("click", confirmRemove);
find("search").addEventListener("input", renderGroups);
find("course-filter").addEventListener("change", renderGroups);
find("status-filter").addEventListener("change", renderGroups);
document.querySelectorAll("[data-close]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});
load();
