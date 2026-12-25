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
			<label htmlFor="tryHandle">Find your weak topics before signing up</label>
			<div>
				<input
					id="tryHandle"
					disabled={loading}
					required
					maxLength={50}
					autoCapitalize="none"
					placeholder="Public LeetCode username"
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

function Progress({ data }) {
	const days = Array.from({ length: 7 }, (_, i) =>
		new Date(Date.now() - (6 - i) * 86400000).toISOString().slice(0, 10),
	);
	const counts = days.map(
		(day) =>
			data.problems.filter((p) => p.solved_at.slice(0, 10) === day).length,
	);
	return (
		<section className="trend">
			<small>LOGGED SOLVES · 7 DAYS UTC</small>
			<div className="bars">
				{counts.map((n, i) => (
					<div key={days[i]} title={days[i]}>
						<b>{n}</b>
						<i style={{ height: 3 + (52 * n) / Math.max(1, ...counts) }} />
						{new Date(days[i]).toLocaleDateString("en", {
							weekday: "short",
							timeZone: "UTC",
						})}
					</div>
				))}
			</div>
		</section>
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
			api("/recommendations?source=" + source)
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
		items: plan ? [...plan.problems, ...plan.alternatives].slice(0, 5) : [],
	};
}

function Today({ me, data }) {
	const [error, show] = useState(""),
		[pending, wait] = useState(false),
		[done, finish] = useState({});
	const lc = usePractice(
		"leetcode",
		JSON.stringify([
			me.last_sync,
			data.problems.map((p) => [p.slug, p.topic, p.needed_hint]),
			Object.keys(data.ratings).filter((k) => k.startsWith("lc:")),
		]),
	);
	const cf = usePractice(
		me.codeforces ? "codeforces" : null,
		JSON.stringify([
			me.codeforces?.synced_at,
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
			finish((old) => ({ ...old, [item.id]: label }));
			await refresh();
		} catch (e) {
			show(e.message);
		} finally {
			wait(false);
		}
	}
	function card(item, index, isReview = false, group = lc, name = "LeetCode") {
		const status =
			done[item?.id] || data.ratings[item?.id]?.result?.replaceAll("_", " ");
		return (
			<article key={index}>
				<small>
					0{index} / {isReview ? "REVIEW" : name.toUpperCase()}
				</small>
				{!item ? (
					<p>
						{isReview
							? "All caught up. Your next review will appear here."
							: group.plan
								? "No more suggestions available."
								: group.error
									? "Suggestions unavailable."
									: "Finding a problem…"}
					</p>
				) : (
					<>
						{!isReview && <div className="focus">Practice · {item.topic}</div>}
						<h3>
							<a href={item.url} target="_blank" rel="noreferrer">
								{item.title} ↗
							</a>
						</h3>
						{item.probability != null && (
							<b>
								Experimental · {Math.round(100 * item.probability)}% in 7 days
							</b>
						)}
						<details>
							<summary>Why this problem?</summary>
							<p>{item.reason}</p>
						</details>
						{status ? (
							<p role="status">✓ {status}</p>
						) : (
							<div className="actions">
								{[
									["solved", "Solved"],
									["needed_hint", "Needed hint"],
									["too_easy", "Too easy"],
									["too_hard", "Too hard"],
								]
									.slice(0, isReview ? 2 : 4)
									.map(([v, label]) => (
										<button
											key={v}
											disabled={pending}
											onClick={() => record(item, v, label, isReview)}
										>
											{label}
										</button>
									))}
							</div>
						)}
					</>
				)}
			</article>
		);
	}
	function more(group, name, skip) {
		if (group.error)
			return (
				<p role="alert">
					{name} · {group.error} <button onClick={group.retry}>Retry</button>
				</p>
			);
		if (!group.plan) return null;
		const rest = group.items.slice(skip);
		return (
			<details className="more">
				<summary>
					{name} ·{" "}
					{rest.length
						? rest.length +
							(rest.length === 1 ? " more problem" : " more problems")
						: "How picks work"}
				</summary>
				<p>{group.plan.notice}</p>
				{rest.map((t) => (
					<section key={t.id}>
						<small>
							{t.topic.toUpperCase()}{" "}
							{t.probability != null
								? " · " + Math.round(100 * t.probability) + "% IN 7 DAYS"
								: ""}
						</small>
						<br />
						<a href={t.url} target="_blank" rel="noreferrer">
							{t.title} ↗
						</a>
						<p>{t.reason}</p>
					</section>
				))}
			</details>
		);
	}
	return (
		<div className="daily">
			<div className="dailyhead">
				<div>
					<small>YOUR DAILY PLAN</small>
					<h2>Today</h2>
					<p>
						{me.codeforces
							? "One review, one LeetCode pick and one Codeforces pick."
							: "One review and two LeetCode picks."}
					</p>
				</div>
				<Progress data={data} />
			</div>
			<div className="tasks">
				{card(review, 1, true)}
				{card(lc.items[0], 2)}
				{me.codeforces
					? card(cf.items[0], 3, false, cf, "Codeforces")
					: card(lc.items[1], 3)}
			</div>
			{error && <p role="alert">{error}</p>}
			{more(lc, "LeetCode", me.codeforces ? 1 : 2)}
			{me.codeforces ? (
				more(cf, "Codeforces", 1)
			) : (
				<p>
					<button
						onClick={() => {
							document.getElementById("cfPanel").open = true;
							document.querySelector("#cfForm input").focus();
						}}
					>
						Connect Codeforces →
					</button>{" "}
					Get a second practice list alongside LeetCode.
				</p>
			)}
			<Pilot me={me} />
			<DeleteAccount />
		</div>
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
