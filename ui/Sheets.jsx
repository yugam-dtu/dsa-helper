import React, { useState, useEffect } from "react";

export function useSheets(data, cf) {
	const [items, load] = useState([]),
		[error, report] = useState("");
	useEffect(() => {
		fetch("/static/sheets.json?v=24")
			.then((r) => {
				if (!r.ok) throw Error();
				return r.json();
			})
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
	return { items, error, synced, done, marks };
}

const equivalents = {
	dp: "Dynamic Programming",
	"dfs and similar": "Graphs",
	graphs: "Graphs",
	dsu: "Graphs",
	greedy: "Greedy Algorithms",
	"binary search": "Binary Search",
	"two pointers": "Sliding Window / 2 Pointer",
	hashing: "Hashing",
	bitmasks: "Bit Manipulation",
	strings: "Strings (Basic and Medium)",
	sortings: "Sorting",
	math: "Maths",
	"number theory": "Maths",
};
function related(item, items, done) {
	for (const tag of item.tags || []) {
		const topic = equivalents[tag];
		if (!topic) continue;
		const subset = items.filter((p) => p.tuf && p.topic === topic && !done(p));
		const pick = subset.find((p) => p.match) || subset[0];
		if (pick) return pick;
	}
}

function Judges({ item }) {
	return (
		<div className="judges">
			{item.tuf && (
				<a href={item.tuf} target="_blank" rel="noreferrer">
					Solve on TUF ↗
				</a>
			)}
			{item.match && (
				<a href={item.url} target="_blank" rel="noreferrer">
					Solve on LeetCode ↗
				</a>
			)}
			{item.id.startsWith("cf:") && (
				<a href={item.url} target="_blank" rel="noreferrer">
					Solve on Codeforces ↗
				</a>
			)}
		</div>
	);
}

export function SheetLinks({ catalog, open, lc, cf, me, select }) {
	const { items, done } = catalog;
	const reserved = new Set([lc.items[0]?.id, cf.items[0]?.id]);
	const picks = ["CP-31", "Striver A2Z"].map((name, index) => {
		const list = items.filter((i) =>
			i.id.startsWith(index ? "az:practice:" : "cf:"),
		);
		const pending = list.filter((i) => !done(i));
		const next =
			pending.find((i) => !reserved.has(i.match || i.id)) || pending[0];
		const count = list.length - pending.length;
		return (
			<article key={name} className={index ? "az" : "cp"}>
				<button onClick={() => open(name)}>
					{name} <span aria-hidden="true">→</span>
				</button>
				{next ? (
					<>
						<a href={next.url} target="_blank" rel="noreferrer">
							{next.name} ↗
						</a>
						<p>
							{next.topic} · {next.level}
						</p>
						<small>
							{count} / {list.length} solved · Sheet order
						</small>
					</>
				) : (
					<p>
						{catalog.error || (list.length ? "Sheet complete" : "Loading…")}
					</p>
				)}
			</article>
		);
	});
	return (
		<div className="paths" aria-label="Next problems">
			{picks}
			{[lc, cf].map((group, i) => {
				const name = i ? "Codeforces" : "LeetCode",
					pick = group.items[0];
				const connect = i && !me.codeforces;
				return (
					<article key={name} className={i ? "forces" : "leet"}>
						<button
							onClick={() => {
								if (connect) {
									open("Account");
									document.getElementById("cfPanel").open = true;
									return;
								}
								select(name);
								document
									.querySelector(".queue")
									.scrollIntoView({ block: "start" });
							}}
						>
							{name} <span aria-hidden="true">→</span>
						</button>
						{connect ? (
							<>
								<p>Connect your public handle for personal picks.</p>
								<button
									onClick={() => {
										open("Account");
										document.getElementById("cfPanel").open = true;
									}}
								>
									Connect account
								</button>
							</>
						) : pick ? (
							<>
								<a href={pick.url} target="_blank" rel="noreferrer">
									{pick.title} ↗
								</a>
								<p>
									{pick.topic} ·{" "}
									{pick.probability != null
										? "Experimental · " +
											Math.round(100 * pick.probability) +
											"% in 7 days"
										: i
											? "Rating match"
											: "Topic match"}
								</p>
								<details>
									<summary>Why this pick?</summary>
									<p>{pick.reason}</p>
								</details>
							</>
						) : group.error ? (
							<>
								<p>{group.error}</p>
								<button onClick={group.retry}>Retry</button>
							</>
						) : (
							<p>{group.plan ? "No more suggestions" : "Finding a problem…"}</p>
						)}
					</article>
				);
			})}
		</div>
	);
}

function ProblemLinks({ i, items, done }) {
	const alternative = i.id.startsWith("cf:") ? related(i, items, done) : null;
	if (!i.tuf && !i.id.startsWith("cf:"))
		return (
			<a href={i.url} target="_blank" rel="noreferrer">
				{i.name} ↗
			</a>
		);
	return (
		<>
			<h3>{i.name}</h3>
			<Judges item={i} />
			{alternative && (
				<details>
					<summary>Related A2Z practice · {alternative.topic}</summary>
					<b>{alternative.name}</b>
					<p>
						Different exercise. This won’t mark the Codeforces problem solved.
					</p>
					<Judges item={alternative} />
				</details>
			)}
		</>
	);
}

export default function Sheets({ me, catalog, cf, cp, open }) {
	const { items, synced, done, marks } = catalog;
	const [topic, filter] = useState(""),
		[rating, rate] = useState(""),
		[q, search] = useState(""),
		[status, choose] = useState("all"),
		[size, more] = useState(10),
		[busy, lock] = useState(false),
		[err, report] = useState(""),
		[lesson, learn] = useState(false);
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
	const rated = list.filter((i) => !rating || i.level === rating);
	const topics = [...new Set(rated.map((i) => i.topic))];
	const group = rated.filter((i) => !topic || topic === i.topic);
	const visible = group.filter(
		(i) =>
			(status === "all" || done(i) === (status === "done")) &&
			[i.name, i.level, i.topic, ...(i.tags || [])]
				.join(" ")
				.toLowerCase()
				.includes(q.trim().toLowerCase()),
	);
	const count = group.filter(done).length;
	function reset(isLesson) {
		learn(isLesson);
		filter("");
		search("");
		rate("");
		more(10);
		choose("all");
	}
	if (catalog.error) return <p role="alert">{catalog.error}</p>;
	return (
		<section className={"card library " + (cp ? "cp" : "az")}>
			<div className="sheetTitle">
				<div>
					<small>{cp ? "Codeforces · 800–1900" : "Take U Forward"}</small>
					<h2>{cp ? "CP-31" : "Striver A2Z"}</h2>
				</div>
				{!cp && (
					<div className="switches">
						{["Problems", "Lessons"].map((title, i) => (
							<button
								key={title}
								aria-pressed={lesson === Boolean(i)}
								onClick={() => reset(Boolean(i))}
							>
								{title}
							</button>
						))}
					</div>
				)}
			</div>
			<b>
				{count} / {group.length} {lesson ? "completed" : "solved"}
			</b>
			<progress
				aria-label="Topic progress"
				value={count}
				max={group.length || 1}
			/>
			<div className="filters">
				{cp && (
					<label>
						Rating
						<select
							value={rating}
							onChange={(e) => {
								rate(e.target.value);
								filter("");
								more(10);
							}}
						>
							<option value="">All ratings</option>
							{[...new Set(list.map((i) => i.level))]
								.sort((a, b) => Number(a) - Number(b))
								.map((r) => (
									<option key={r}>{r}</option>
								))}
						</select>
					</label>
				)}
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
							const rows = rated.filter((i) => i.topic === t);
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
				{cp ? (
					me.codeforces ? (
						cf.error ? (
							"History unavailable. Showing saved results."
						) : cf.plan ? (
							"Public accepts and your Recall marks. Search any tag."
						) : (
							"Loading Codeforces history…"
						)
					) : (
						<>
							{" "}
							<button
								className="linkAccount"
								onClick={() => {
									open("Account");
									document.getElementById("cfPanel").open = true;
								}}
							>
								Link Codeforces
							</button>{" "}
							to sync public solves, or mark them manually.
						</>
					)
				) : lesson ? (
					"Tick lessons as you study. These do not count as solves."
				) : (
					"Matched from your Recall log. Sync imports the latest 20 LeetCode accepts. Tick older or external solves here."
				)}
			</p>
			{err && <p role="alert">{err}</p>}
			{!visible.length && (
				<p>
					{items.length ? (
						<>
							No matches.{" "}
							<button onClick={() => reset(lesson)}>Clear filters</button>
						</>
					) : (
						"Loading…"
					)}
				</p>
			)}
			{visible.slice(0, size).map((i) => (
				<div key={i.id} className="pickrow">
					<div>
						<small>
							{i.topic} · {i.level} {i.match ? "· LeetCode" : ""}
						</small>
						<ProblemLinks i={i} items={items} done={done} />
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
