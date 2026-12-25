import React, { useState, useEffect } from "react";

export default function Sheets({ me, data, cf }) {
	const [items, load] = useState([]),
		[cp, switchTo] = useState(false),
		[topic, filter] = useState(""),
		[q, search] = useState(""),
		[status, choose] = useState("all"),
		[size, more] = useState(10),
		[busy, lock] = useState(false),
		[err, report] = useState(""),
		[lesson, learn] = useState(false);
	useEffect(() => {
		fetch("/static/sheets.json")
			.then((r) => r.json())
			.then(load)
			.catch(() => report("Could not load sheets. Reload to retry."));
	}, []);
	const marks = new Set(data.sheet || []);
	const auto = new Set([
		...data.problems.map((p) => "lc:" + p.slug),
		...(data.completed || []),
		...(cf.plan?.completed || []),
	]);
	for (const [id, v] of Object.entries(data.ratings))
		if (["needed_hint", "solved"].includes(v.result)) auto.add(id);
	const synced = (i) => auto.has(i.match || i.id);
	const done = (i) => synced(i) || marks.has(i.id);
	async function mark(i) {
		lock(true);
		report("");
		try {
			await api("/practice/sheet", "PUT", {
				item: i.id,
				done: !marks.has(i.id),
			});
			await refresh();
		} catch (e) {
			report(e.message);
		} finally {
			lock(false);
		}
	}
	const list = items.filter((i) =>
		cp
			? i.id.startsWith("cf:")
			: i.id.startsWith("az:") && (i.level === "Lesson") === lesson,
	);
	const topics = [...new Set(list.map((i) => i.topic))];
	const group = list.filter((i) => !topic || topic === i.topic);
	const visible = group.filter(
		(i) =>
			(status === "all" || done(i) === (status === "done")) &&
			[i.name, i.level, i.topic, ...(i.tags || [])]
				.join(" ")
				.toLowerCase()
				.includes(q.trim().toLowerCase()),
	);
	const count = group.filter(done).length;
	function reset(value, isLesson) {
		switchTo(value);
		learn(isLesson);
		filter("");
		search("");
		more(10);
		choose("all");
	}
	return (
		<section className="card library">
			<small>TOPIC PRACTICE</small>
			<div className="switches">
				{[
					["Striver A2Z", false, false],
					["CP-31", true, false],
					["Lessons", false, true],
				].map(([label, c, l]) => (
					<button
						key={label}
						aria-pressed={cp === c && lesson === l}
						onClick={() => reset(c, l)}
					>
						{label}
					</button>
				))}
			</div>
			<h2>
				{topic || (cp ? "CP-31" : lesson ? "A2Z lessons" : "Striver A2Z")}
			</h2>
			<b>
				{count} / {group.length} {lesson ? "completed" : "solved"}
			</b>
			<progress
				aria-label="Topic progress"
				value={count}
				max={group.length || 1}
			/>
			<div className="filters">
				<label>
					Topic
					<select
						value={topic}
						onChange={(e) => {
							filter(e.target.value);
							more(10);
						}}
					>
						<option value="">All topics</option>
						{topics.map((t) => {
							const rows = list.filter((i) => i.topic === t);
							return (
								<option value={t} key={t}>
									{t} ({rows.filter(done).length}/{rows.length})
								</option>
							);
						})}
					</select>
				</label>
				<label>
					Search
					<input
						type="search"
						placeholder={cp ? "Name, tag or rating" : "Problem or topic"}
						value={q}
						onChange={(e) => {
							search(e.target.value);
							more(10);
						}}
					/>
				</label>
				<label>
					Status
					<select
						value={status}
						onChange={(e) => {
							choose(e.target.value);
							more(10);
						}}
					>
						<option value="all">All</option>
						<option value="open">Remaining</option>
						<option value="done">Complete</option>
					</select>
				</label>
			</div>
			<p>
				{cp
					? me.codeforces
						? cf.error
							? "History unavailable. Showing saved results."
							: cf.plan
								? "Public accepts and your Recall marks. Search any tag."
								: "Loading Codeforces history…"
						: "Link Codeforces in Account to sync. Manual marks work now."
					: lesson
						? "Tick lessons as you study. These do not count as solves."
						: "Matched from your Recall log. Sync imports the latest 20 LeetCode accepts. Tick older or external solves here."}
			</p>
			{err && <p role="alert">{err}</p>}
			{!visible.length && (
				<p>
					{items.length
						? "No matches. Try another topic or status."
						: "Loading…"}
				</p>
			)}
			{visible.slice(0, size).map((i) => (
				<div key={i.id} className="pickrow">
					<div>
						<small>
							{i.topic} · {i.level} {i.match ? "· LeetCode" : ""}
						</small>
						<a href={i.url} target="_blank" rel="noreferrer">
							{i.name} ↗
						</a>
					</div>
					{synced(i) ? (
						<strong>✓ In log</strong>
					) : (
						<button
							disabled={busy}
							aria-label={i.name + " complete"}
							aria-pressed={done(i)}
							onClick={() => mark(i)}
						>
							{done(i) ? "✓ Undo" : lesson ? "Done" : "Solved"}
						</button>
					)}
				</div>
			))}
			{size < visible.length && (
				<button onClick={() => more(size + 10)}>
					Show {Math.min(10, visible.length - size)} more
				</button>
			)}
			<p>
				<a
					href={
						cp
							? "https://www.tle-eliminators.com/cp-sheet"
							: "https://takeuforward.org/prep-hub/strivers-a2z-dsa-sheet"
					}
					target="_blank"
					rel="noreferrer"
				>
					{cp
						? "CP-31 by Priyansh Agarwal · TLE Eliminators"
						: "Striver A2Z · Take U Forward"}{" "}
					↗
				</a>{" "}
				·{" "}
				{cp
					? "Grouped by primary tag."
					: "Some exercises require a provider account."}
			</p>
		</section>
	);
}
