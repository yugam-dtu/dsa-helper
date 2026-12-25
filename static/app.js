const el = (id) => document.getElementById(id);
let token = "",
	signup = true,
	dueOnly = false,
	data;

async function api(path, method = "GET", body) {
	const headers = { "Content-Type": "application/json" };
	if (token) headers.Authorization = "Bearer " + token;
	const response = await fetch(path, {
		method,
		headers,
		body: JSON.stringify(body),
	});
	if (response.status === 401 && token) location.reload();
	const result = await response.json();
	if (!response.ok) throw Error(result.detail || "Request failed");
	return result;
}

function on(id, event, action) {
	el(id).addEventListener(event, async (e) => {
		e.preventDefault();
		const button = e.submitter || e.currentTarget;
		button.disabled = true;
		el("notice").textContent =
			el("error").textContent =
			el("authError").textContent =
				"";
		try {
			await action();
		} catch (err) {
			el(
				el("access").open
					? "authError"
					: el("editor").open
						? "error"
						: "notice",
			).textContent = err.message;
		} finally {
			button.disabled = false;
		}
	});
}

on("toggle", "click", () => {
	signup = !signup;
	el("handle").hidden = el("auth").elements.leetcode.disabled = !signup;
	el("auth").elements.password.autocomplete = signup
		? "new-password"
		: "current-password";
	el("mode").textContent = el("submitAuth").textContent = signup
		? "Create account"
		: "Sign in";
	el("toggle").textContent = signup
		? "I already have an account"
		: "Create a new account";
});
on("auth", "submit", async () => {
	const fields = Object.fromEntries(new FormData(el("auth")));
	token = (await api(signup ? "/signup" : "/login", "POST", fields))
		.access_token;
	el("auth").reset();
	el("access").close();
	el("nav").hidden = true;
	window.scrollTo(0, 0);
	el("tracker").hidden = el("logout").hidden = false;
	el("welcome").hidden = true;
	await refresh();
});
on("logout", "click", () => location.reload());
on("profile", "submit", async () => {
	await api(
		"/me/leetcode",
		"PUT",
		Object.fromEntries(new FormData(el("profile"))),
	);
	await refresh();
});
on("sync", "click", async () => {
	try {
		await api("/sync", "POST");
	} finally {
		await refresh();
	}
});

const date = (value) =>
	new Date(value).toLocaleString(undefined, {
		dateStyle: "medium",
		timeStyle: "short",
	});
async function refresh() {
	const me = await api("/me");
	el("greeting").textContent = "Hi, " + me.login;
	el("account").textContent =
		me.login + " · LeetCode @" + me.leetcode + " · Edit";
	el("profile").elements.leetcode.value = me.leetcode;
	showCodeforces(me.codeforces);
	el("status").textContent = me.status + " Next sync: " + date(me.next_sync);
	data = await api("/practice");
	window.showToday?.(me, data);
	render();
}

function node(tag, text, parent) {
	const item = document.createElement(tag);
	item.textContent = text;
	parent.append(item);
	return item;
}

function render() {
	renderInsights(data.insights);
	el("total").textContent =
		data.due_now.length + " due · " + data.problems.length + " tracked";
	el("list").replaceChildren();
	el("weak").replaceChildren();
	if (!data.weak_topics.length)
		el("weak").textContent =
			"Tag problems and mark hints to see patterns here.";
	for (const w of data.weak_topics) {
		const line = node("div", w.topic, el("weak"));
		node("b", w.hints + " / " + w.rated, line);
	}
	for (const p of data.problems) {
		const due = data.due_now.includes(p.slug);
		if (dueOnly && !due) continue;
		const article = node("article", "", el("list"));
		const link = node("a", p.title, article);
		link.href = "https://leetcode.com/problems/" + p.slug + "/";
		link.target = "_blank";
		link.rel = "noreferrer";
		const hint =
			p.needed_hint === null ? "Unrated" : p.needed_hint ? "Hint used" : "Solo";
		node(
			"p",
			[
				p.topic || "No topic",
				hint,
				(due ? "Due now · " : "Review · ") + date(p.due),
			].join(" · "),
			article,
		);
		const days = data.intervals[p.stage];
		const start = new Date(new Date(p.due).getTime() - days * 86400000);
		const why =
			p.stage === 0
				? Math.abs(start - new Date(p.solved_at)) < 1000
					? "First review after solve"
					: "Hint reset"
				: "Solo review · stage " + p.stage;
		node(
			"p",
			why +
				" on " +
				date(start) +
				" + " +
				days +
				(days === 1 ? " day" : " days"),
			article,
		).className = "why";
		const bar = node("div", "", article);
		bar.className = "bar";
		node("button", "Edit", bar).onclick = () => edit(p);
		for (const needed_hint of [true, false]) {
			const button = node(
				"button",
				needed_hint ? "Used hint" : "Solved alone",
				bar,
			);
			button.onclick = async () => {
				for (const b of bar.children) b.disabled = true;
				try {
					await api("/problems/" + p.slug + "/review", "POST", { needed_hint });
					await refresh();
				} catch (err) {
					el("notice").textContent = err.message;
					for (const b of bar.children) b.disabled = false;
				}
			};
		}
	}
	if (!el("list").children.length)
		el("list").textContent = dueOnly
			? "All caught up."
			: "Sync now or add a past solve to begin.";
}
on("filter", "click", () => {
	dueOnly = !dueOnly;
	el("filter").textContent = dueOnly ? "Show all" : "Due only";
	render();
});

function edit(p) {
	const f = el("problem").elements;
	el("heading").textContent = p ? "Edit problem" : "Add a past solve";
	f.slug.value = p?.slug || "";
	f.slug.readOnly = el("date").hidden = f.when.disabled = Boolean(p);
	const now = new Date();
	f.when.value = new Date(now - now.getTimezoneOffset() * 60000)
		.toISOString()
		.slice(0, 16);
	f.topic.value = p?.topic || "";
	f.hint.value = String(p?.needed_hint ?? "");
	el("error").textContent = "";
	el("editor").showModal();
}
on("add", "click", () => edit());
on("cancel", "click", () => el("editor").close());
on("problem", "submit", async () => {
	const f = el("problem").elements;
	const body = {
		topic: f.topic.value.trim() || null,
		needed_hint: JSON.parse(f.hint.value || "null"),
	};
	if (f.slug.readOnly) await api("/problems/" + f.slug.value, "PATCH", body);
	else
		await api("/problems", "POST", {
			...body,
			slug: f.slug.value,
			solved_at: new Date(f.when.value).toISOString(),
		});
	el("editor").close();
	await refresh();
});

// Read saved results without triggering another request to LeetCode.
setInterval(async () => {
	if (
		!token ||
		document.hidden ||
		el("editor").open ||
		el("profile").closest("details").open ||
		el("sync").disabled ||
		document.querySelector("#list button:disabled")
	)
		return;
	try {
		await refresh();
	} catch (err) {
		el("notice").textContent = err.message;
	}
}, 60000);

function renderInsights(info) {
	const { solved, activity, plan, groups, updated } = info;
	const waiting = "Click Sync now to load your public profile.";
	const expanded = new Set(
		[...el("groups").querySelectorAll("details[open]")].map(
			(d) => d.dataset.level,
		),
	);
	for (const id of ["counts", "week", "groups", "plan"])
		el(id).replaceChildren();
	el("solved").textContent = solved
		? solved.solvedProblem + " problems solved"
		: "Awaiting sync";
	if (solved) {
		for (const level of ["Easy", "Medium", "Hard"]) {
			node(
				"span",
				level + " " + solved[level.toLowerCase() + "Solved"],
				el("counts"),
			);
		}
	}
	el("streak").textContent = activity
		? activity.current + (activity.current === 1 ? " day" : " days")
		: "Awaiting sync";
	el("today").textContent = waiting;
	if (activity) {
		for (const day of activity.week) {
			const name = new Date(day.date + "T00:00:00Z").toLocaleDateString(
				undefined,
				{ weekday: "short", timeZone: "UTC" },
			);
			const cell = node("span", name, el("week"));
			cell.title =
				day.date + (day.active ? " · Submitted" : " · No submission");
			cell.setAttribute("aria-label", cell.title);
			if (day.active) cell.className = "active";
		}
		el("today").textContent =
			(activity.today ? "Done today! " : "Submit on LeetCode today. ") +
			"Any submission counts, even an unsuccessful one. Local reviews don’t count.";
	}
	el("updated").textContent = updated
		? "Public stats updated " + date(updated)
		: waiting;
	for (const [level, g] of Object.entries(groups)) {
		const box = node("details", "", el("groups"));
		box.dataset.level = level;
		box.open = expanded.has(level);
		const summary = node("summary", "", box);
		node(
			"b",
			level === "intermediate"
				? "Intermediate"
				: level[0].toUpperCase() + level.slice(1),
			summary,
		);
		node("div", g.covered + " topics · " + g.total + " tag solves", summary);
		if (!g.topics.length) node("p", "No topics reported.", box);
		for (const tag of g.topics) {
			const line = node("div", tag.tagName, box);
			node("b", tag.problemsSolved, line);
		}
	}
	if (!plan.length)
		el("plan").textContent = updated
			? "No pending reviews or public topics yet. Add a past solve to begin."
			: waiting;
	for (const item of plan) {
		const box = node("div", "", el("plan"));
		const title = node(item.url ? "a" : "b", item.title, box);
		if (item.url) {
			title.href = item.url;
			title.target = "_blank";
			title.rel = "noreferrer";
		}
		node("p", item.reason, box);
	}
}

function openAccount(create) {
	if (signup !== create) el("toggle").click();
	el("movie").pause();
	el("access").showModal();
	el("auth").elements.login.focus();
}
on("login", "click", () => openAccount(false));
on("begin", "click", () => openAccount(true));
on("closeAuth", "click", () => el("access").close());
on("hintDemo", "click", () => {
	el("demoResult").textContent =
		"Next review · Tomorrow. Try it without the hint.";
});
on("soloDemo", "click", () => {
	el("demoResult").textContent =
		"Next review · In 3 days. Another solo solve earns 7 days.";
});

el("watch").addEventListener("click", () => {
	el("film").scrollIntoView({ block: "center" });
	el("movie")
		.play()
		.catch(() => el("movie").focus());
});
if (location.hash === "#film") el("movie").scrollIntoView({ block: "center" });

function showCodeforces(cf) {
	const input = el("cfForm").elements.handle;
	if (!el("cfPanel").open || !input.value) input.value = cf?.handle || "";
	el("cfClear").hidden = !cf;
	el("cfTitle").textContent = cf
		? "Codeforces · " +
			cf.handle +
			" · " +
			cf.solved +
			" solved in " +
			cf.submissions +
			" recent submissions" +
			(cf.error ? " · Sync issue" : "")
		: "Connect Codeforces (optional)";
	el("cfInfo").textContent = cf
		? (cf.error ? cf.error + " " : "") +
			"Last synced " +
			date(cf.synced_at) +
			". Distinct accepted contest problems in this snapshot only. Sync now refreshes both accounts. Results are cached for 5 minutes."
		: "Your LeetCode review schedule stays separate.";
}
async function saveCodeforces(handle) {
	const feedback = el("cfFeedback");
	feedback.textContent = handle
		? "Checking the public handle…"
		: "Removing the snapshot…";
	el("cfSave").disabled = el("cfClear").disabled = true;
	try {
		const me = await api("/me/codeforces", "PUT", { handle });
		await refresh();
		el("cfForm").elements.handle.value = me.codeforces?.handle || "";
		showCodeforces(me.codeforces);
		feedback.textContent = handle
			? "Codeforces connected."
			: "Codeforces unlinked.";
	} catch (err) {
		feedback.textContent = err.message;
	} finally {
		el("cfSave").disabled = el("cfClear").disabled = false;
	}
}
on("cfForm", "submit", () =>
	saveCodeforces(el("cfForm").elements.handle.value.trim()),
);
on("cfClear", "click", () => saveCodeforces(null));

function openSheetLogin() {
	if (!token && ["#cp31", "#a2z"].includes(location.hash)) openAccount(false);
}
window.addEventListener("hashchange", openSheetLogin);
openSheetLogin();
el("access").addEventListener("close", () => {
	if (!token && ["#cp31", "#a2z"].includes(location.hash))
		history.replaceState(null, "", location.pathname + location.search);
});
