import Heatmap from "./Heatmap";
import Sheets, { SheetLinks, useSheets } from "./Sheets";
import { createPortal } from "react-dom";
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";

function Preview() {
	const [handle, setHandle] = useState(""),
		[topics, setTopics] = useState(null),
		[message, setMessage] = useState(""),
		[loading, setLoading] = useState(false);
	async function submit(e) {
		e.preventDefault();
		setLoading(true);
		setMessage("Reading public topic counts…");
		setTopics(null);
		try {
			const info = await api("/preview", "POST", { leetcode: handle.trim() });
			setMessage(
				info.topics.length
					? "Practice topics with your lowest public solve counts"
					: "No supported public topics available yet.",
			);
			setTopics(info.topics);
		} catch (e) {
			setMessage(e.message);
		} finally {
			setLoading(false);
		}
	}
	return (
		<form className="preview" onSubmit={submit}>
			<label htmlFor="tryHandle">LeetCode username</label>
			<div>
				<input
					id="tryHandle"
					disabled={loading}
					required
					maxLength={50}
					autoCapitalize="none"
					placeholder="Enter your public handle"
					value={handle}
					onChange={(e) => {
						setHandle(e.target.value);
						setTopics(null);
						setMessage("");
					}}
				/>
				<button disabled={loading}>Preview →</button>
			</div>
			<p role="status">{message}</p>
			{topics && (
				<>
					<div>
						{topics.map((t) => (
							<span key={t}>{t}</span>
						))}
					</div>
					<button
						type="button"
						onClick={() => {
							openAccount(true);
							document.querySelector("#auth [name=leetcode]").value =
								handle.trim();
						}}
					>
						Save my progress →
					</button>
				</>
			)}
		</form>
	);
}

function Progress({ dates: solves }) {
	const today = new Date().toISOString().slice(0, 10);
	const dates = Array.from({ length: 7 }, (_, i) =>
		new Date(Date.parse(today) - (6 - i) * 86400000).toISOString().slice(0, 10),
	);
	const logged = new Map(dates.map((d) => [d, 0]));
	for (const day of solves) {
		if (logged.has(day)) logged.set(day, logged.get(day) + 1);
	}
	let total = 0;
	const points = dates.map((day, i) => {
		const n = logged.get(day);
		total += n;
		return {
			day,
			n,
			total,
			x: 35 + 50 * i,
			label: new Date(day).toLocaleDateString("en", {
				weekday: "short",
				timeZone: "UTC",
			}),
		};
	});
	const y = (p) => 134 - (p.total * 100) / Math.max(1, total);
	// Short, slightly uneven strokes between exact day totals.
	const line = points
		.map((p, i) => {
			if (!i) return "M" + p.x + " " + y(p);
			const start = y(points[i - 1]),
				end = y(p);
			return [0.28, 0.51, 0.76, 1]
				.map(
					(t, k) =>
						"L" +
						(p.x - 50 + t * 50) +
						" " +
						(start +
							(end - start) * t +
							(start === end ? 0 : [-0.6, 0.45, -0.3, 0][k])),
				)
				.join(" ");
		})
		.join(" ");
	return (
		<figure className="trend">
			<figcaption>
				Practice history <span>7 days · UTC</span>
			</figcaption>
			<svg
				viewBox="0 0 364 171"
				role="img"
				aria-label={
					"Cumulative logged solves. " +
					points.map((p) => p.day + " " + p.total).join(", ")
				}
			>
				<path
					d="M17 13l.6 53-.9 69 100-.7 79 1 150-.5"
					stroke="currentColor"
					fill="none"
					strokeWidth="1.8"
				/>
				<path
					className="pen"
					d={line}
					fill="none"
					pathLength="1"
					stroke="#e3522c"
					strokeWidth="3"
					strokeLinejoin="round"
				/>
				{points.map((p) => (
					<g key={p.day}>
						<title>
							{p.day} · {p.n} logged
						</title>
						<circle
							cx={p.x}
							cy={y(p)}
							r="3.6"
							fill="#fffdf6"
							stroke="#d74725"
							strokeWidth="2"
						/>
						<text x={p.x} y={y(p) - 10}>
							{p.total}
						</text>
						<text x={p.x} y="158">
							{p.label}
						</text>
					</g>
				))}
			</svg>
			<p>
				{total} logged {total === 1 ? "solve" : "solves"} · running total over 7
				days
			</p>
		</figure>
	);
}
function Pilot({ me }) {
	const [joined, set] = useState(me.pilot),
		[message, show] = useState(""),
		[busy, wait] = useState(false);
	async function submit(e) {
		e.preventDefault();
		const form = e.currentTarget;
		wait(true);
		try {
			if (joined) {
				await api("/pilot/comment", "POST", { message: form.comment.value });
				show("Feedback saved. Thank you!");
				form.reset();
			} else {
				await api("/pilot", "POST");
				set(true);
				show("Welcome to the pilot.");
			}
		} catch (e) {
			show(e.message);
		} finally {
			wait(false);
		}
	}
	return (
		<details>
			<summary>Student pilot · 10 places</summary>
			<form onSubmit={submit}>
				{joined ? (
					<label>
						What confused you today? Please leave out personal details.
						<textarea required maxLength={600} name="comment" />
					</label>
				) : (
					<p>
						Try your daily plan and tell us where you got stuck. Feedback is
						linked to your tracker account.
					</p>
				)}
				<button disabled={busy}>
					{joined ? "Save feedback" : "Join pilot"}
				</button>
				<p role="status">{message}</p>
			</form>
		</details>
	);
}

function DeleteAccount() {
	const [message, show] = useState("");
	async function submit(e) {
		e.preventDefault();
		if (
			!confirm(
				"Permanently delete your Recall account, practice history and feedback?",
			)
		)
			return;
		try {
			await api("/me", "DELETE", { password: e.currentTarget.password.value });
			location.reload();
		} catch (e) {
			show(e.message);
		}
	}
	return (
		<details>
			<summary>Delete account and data</summary>
			<form onSubmit={submit}>
				<p>
					Removes your account, history and feedback from Recall. Public
					profiles stay unchanged. Backups may retain earlier copies until
					expiry.
				</p>
				<label>
					Recall password
					<input
						required
						type="password"
						autoComplete="current-password"
						name="password"
					/>
				</label>
				<button>Delete permanently</button>
				<p role="alert">{message}</p>
			</form>
		</details>
	);
}

function usePractice(source, version) {
	const [plan, set] = useState(null),
		[error, show] = useState(""),
		[retry, again] = useState(0);
	useEffect(() => {
		let active = true;
		set(null);
		show("");
		if (source)
			api("/recommendations?limit=10&source=" + source)
				.then((result) => {
					if (active) set(result);
				})
				.catch((e) => {
					if (active) show(e.message);
				});
		return () => {
			active = false;
		};
	}, [source, version, retry]);
	return {
		plan,
		error,
		retry: () => again(retry + 1),
		items: plan ? [...plan.problems, ...plan.alternatives].slice(0, 10) : [],
	};
}

function Today({ me, data }) {
	const [error, show] = useState(""),
		[pending, wait] = useState(false);
	const lc = usePractice(
		"leetcode",
		JSON.stringify([
			me.last_sync,
			data.sheet,
			data.problems.map((p) => [p.slug, p.topic, p.needed_hint]),
			Object.keys(data.ratings).filter((k) => k.startsWith("lc:")),
		]),
	);
	const cf = usePractice(
		me.codeforces ? "codeforces" : null,
		JSON.stringify([
			me.codeforces?.synced_at,
			data.sheet,
			Object.keys(data.ratings).filter((k) => k.startsWith("cf:")),
		]),
	);
	const due = data.problems.filter((p) => data.due_now.includes(p.slug));
	const p = due.find((p) => p.needed_hint) || due[0];
	const review = p
		? {
				id: p.slug,
				title: p.title,
				url: "https://leetcode.com/problems/" + p.slug + "/",
				reason: p.needed_hint
					? "Last time you used a hint. Try recalling the key idea first."
					: "This is your oldest due review.",
			}
		: null;
	async function record(item, value, label, isReview) {
		wait(true);
		show("");
		try {
			if (isReview)
				await api("/problems/" + item.id + "/review", "POST", {
					needed_hint: value === "needed_hint",
				});
			else await api("/feedback", "POST", { problem: item.id, result: value });
			show("Saved · " + item.title + " · " + label);
			await refresh();
		} catch (e) {
			show(e.message);
		} finally {
			wait(false);
		}
	}
	function reviewCard() {
		return (
			<article>
				<small>REVIEW</small>
				{review ? (
					<>
						<h3>
							<a href={review.url} target="_blank" rel="noreferrer">
								{review.title} ↗
							</a>
						</h3>
						<p>{review.reason}</p>
						<div className="actions">
							{["Solved", "Needed hint"].map((label, i) => (
								<button
									key={label}
									disabled={pending}
									onClick={() =>
										record(review, i ? "needed_hint" : "solved", label, true)
									}
								>
									{label}
								</button>
							))}
						</div>
					</>
				) : (
					<p>All caught up. Your next review will appear here.</p>
				)}
			</article>
		);
	}
	const catalog = useSheets(data, cf);
	const solveDays = Object.values({
		...data.solve_dates,
		...cf.plan?.cf_dates,
	});
	const charts = (
		<>
			<Heatmap dates={solveDays} activity={data.leetcode_activity}
                cfDates={me.codeforces ? Object.values(cf.plan?.cf_dates ?? data.cf_dates ?? {}) : null}
                pending={!cf.plan && !cf.error} failed={!!cf.error} />
			<Progress dates={solveDays} />
		</>
	);
	const [view, open] = useState(
			() =>
				({ "#cp31": "CP-31", "#a2z": "Striver A2Z" })[location.hash] || "Today",
		),
		[provider, select] = useState("LeetCode");
	useEffect(() => {
		if (["#cp31", "#a2z"].includes(location.hash))
			history.replaceState(null, "", location.pathname + location.search);
		for (const [id, name] of [
			["settings", "Account"],
			["stats", "Progress"],
			["reviews", "Reviews"],
		])
			document.getElementById(id).hidden = view !== name;
	}, [view]);
	const group = provider === "LeetCode" ? lc : cf;
	return (
		<>
			{createPortal(
				<button
					aria-pressed={view === "Account"}
					onClick={() => open("Account")}
				>
					Account
				</button>,
				document.getElementById("accountNav"),
			)}
			<div className="switches sections">
				{["Today", "CP-31", "Striver A2Z", "Reviews", "Progress"].map((t) => (
					<button key={t} aria-pressed={view === t} onClick={() => open(t)}>
						{t}
					</button>
				))}
			</div>
			{view === "Progress" &&
				createPortal(charts, document.getElementById("history"))}
			{(view === "CP-31" || view === "Striver A2Z") && (
				<Sheets
					key={view}
					me={me}
					catalog={catalog}
					cf={cf}
					cp={view === "CP-31"}
					open={open}
				/>
			)}
			{view === "Today" && (
				<div className="daily">
					<SheetLinks
						catalog={catalog}
						open={open}
						lc={lc}
						cf={cf}
						me={me}
						select={select}
					/>
					<div className="dailyhead">
						<div>
							<small>YOUR DAILY PLAN</small>
							<h2>Today</h2>
							<p>Pick a sheet or try a personal suggestion.</p>
						</div>
						{charts}
					</div>
					<div className="tasks">{reviewCard()}</div>
					{error && <p role="status">{error}</p>}
					<section className="queue">
						<h2>Next 10</h2>
						<div className="switches">
							{["LeetCode", "Codeforces"].map((t) => (
								<button
									key={t}
									aria-pressed={provider === t}
									onClick={() => select(t)}
								>
									{t}
								</button>
							))}
						</div>
						{provider === "Codeforces" && !me.codeforces ? (
							<button
								onClick={() => {
									open("Account");
									document.getElementById("cfPanel").open = true;
								}}
							>
								Connect Codeforces →
							</button>
						) : group.error ? (
							<p role="alert">
								{group.error} <button onClick={group.retry}>Retry</button>
							</p>
						) : !group.plan ? (
							<p>Finding problems…</p>
						) : (
							<>
								<p>{group.plan.notice}</p>
								{!group.items.length && (
									<p>No suggestions left. Try CP-31 or Striver A2Z.</p>
								)}
								{group.items.map((t, i) => (
									<div key={t.id} className="pickrow">
										<div>
											<small>
												{String(i + 1).padStart(2, "0")} / {t.topic}
												{t.probability != null
													? " · " +
														Math.round(t.probability * 100) +
														"% in 7 days"
													: ""}
											</small>
											<a href={t.url} target="_blank" rel="noreferrer">
												{t.title} ↗
											</a>
											<details>
												<summary>Why &amp; feedback</summary>
												<p>{t.reason}</p>
												<div className="actions">
													{[
														"Solved",
														"Needed hint",
														"Too easy",
														"Too hard",
													].map((label) => (
														<button
															key={label}
															disabled={pending}
															onClick={() =>
																record(
																	t,
																	label.toLowerCase().replace(" ", "_"),
																	label,
																	false,
																)
															}
														>
															{label}
														</button>
													))}
												</div>
											</details>
										</div>
									</div>
								))}
							</>
						)}
					</section>
				</div>
			)}
			{createPortal(
				<>
					<Pilot me={me} />
					<DeleteAccount />
				</>,
				document.getElementById("extras"),
			)}
		</>
	);
}
createRoot(document.getElementById("previewRoot")).render(<Preview />);
const root = createRoot(document.getElementById("dailyRoot"));
window.showToday = (me, data) =>
	root.render(
		<Today
			key={me.login + me.leetcode + (me.codeforces?.handle || "")}
			me={me}
			data={data}
		/>,
	);
