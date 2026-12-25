import React, { useEffect, useState } from "react";

const DAY = 86400000;
const short = (d) => d.toISOString().slice(0, 10);
function columns() {
	return innerWidth < 560 ? 14 : innerWidth < 960 ? 26 : 53;
}

export default function Heatmap({ dates, activity, cfDates, pending, failed }) {
    const [mode, choose] = useState("Logged solves");
    const lc = mode === "LeetCode", cf = mode === "Codeforces";
    const notice = lc && !activity ? "Use Sync now to load your public LeetCode calendar." :
        cf && !cfDates ? "Link Codeforces in Account to load your history." : "";
	const [weeks, setWeeks] = useState(columns),
		[back, page] = useState(0),
		[picked, inspect] = useState("");
	useEffect(() => {
		function resize() {
			if (weeks === columns()) return;
			setWeeks(columns());
			page(0);
			inspect("");
		}
		window.addEventListener("resize", resize);
		return () => window.removeEventListener("resize", resize);
	}, [weeks]);
	const now = new Date(),
		today = Date.parse(short(now)),
		first = today - 364 * DAY;
	const counts = new Map();
	const lower = short(new Date(first)),
		upper = short(now);
	if (lc) {
        for (const [d, n] of Object.entries(activity || {}))
            if (d >= lower && d <= upper && n > 0) counts.set(d, n);
    } else for (const d of (cf ? cfDates || [] : dates))
		if (d >= lower && d <= upper) counts.set(d, (counts.get(d) || 0) + 1);
	const start =
		today - (((now.getUTCDay() + 6) % 7) + 7 * (weeks - 1 + back)) * DAY;
	const cells = Array.from(
		{ length: weeks * 7 },
		(_, i) => new Date(start + i * DAY),
	);
	const number = (d) => counts.get(d) || 0;
	const description = (d) =>
		d + " · " + number(d) + (lc ? " submission" : " solve") + (number(d) === 1 ? "" : "s");
	const total = [...counts.values()].reduce((a, b) => a + b, 0);
	function move(step) {
		page(Math.max(0, Math.min(53 - weeks, back + step)));
		inspect("");
	}
	return (
		<section className="heat" aria-label="Solve calendar">
			<div role="group" aria-label="Calendar source" className="sources">
                {["Logged solves", "LeetCode", "Codeforces"].map(name => (
                    <button key={name} aria-pressed={name === mode} onClick={() => {choose(name); inspect("");}}>{name}</button>
                ))}
            </div>
            {notice ? <p role="status">{notice}</p> : <>
            <div className="heatTop">
				<h3>
					{total} {lc ? (total === 1 ? "submission" : "submissions") : (total === 1 ? "problem solved" : "problems solved")}{" "}
					<span>in the last year</span>
				</h3>
				{weeks < 53 && (
					<div>
						<button
							aria-label="Earlier weeks"
							disabled={back === 53 - weeks}
							onClick={() => move(weeks)}
						>
							‹
						</button>
						<button
							aria-label="Later weeks"
							disabled={!back}
							onClick={() => move(-weeks)}
						>
							›
						</button>
					</div>
				)}
			</div>
			{lc && <p>Public LeetCode activity includes retries and unsuccessful attempts.</p>}
            {cf && <p>{pending ? "Loading public history…" : failed ? "History refresh failed. Showing cached solves only." : "Latest recorded acceptance per Codeforces problem · UTC"}</p>}
            <div className="matrix" style={{ "--cols": weeks }}>
				{cells.map((date, i) => {
					const d = short(date),
						n = number(d);
					const month =
						i % 7 === 0 &&
						date.toLocaleDateString("en", {
							month: "short",
							timeZone: "UTC",
						});
					return (
						<React.Fragment key={d}>
							{i % 7 === 0 && (
								<span>
									{((i === 0 && date.getUTCDate() < 18) ||
										date.getUTCDate() <= 7) &&
									i < (weeks - 1) * 7
										? month
										: ""}
								</span>
							)}
							{date < first || date > today ? (
								<i />
							) : (
								<button
									aria-label={description(d)}
									title={description(d)}
									data-level={Math.min(4, n)}
									onFocus={() => inspect(d)}
									onMouseEnter={() => inspect(d)}
									onClick={() => inspect(d)}
									tabIndex={
										d ===
										(picked ||
											short(
												new Date(
													Math.min(today, start + (weeks * 7 - 1) * DAY),
												),
											))
											? 0
											: -1
									}
									onKeyDown={(e) => {
										const step = {
											ArrowRight: 7,
											ArrowLeft: -7,
											ArrowUp: -1,
											ArrowDown: 1,
										}[e.key];
										if (step) {
											e.preventDefault();
											const target = cells[i + step];
											if (target)
												e.currentTarget.parentNode
													.querySelector(
														'[aria-label^="' + short(target) + '"]',
													)
													?.focus();
										}
									}}
								/>
							)}
						</React.Fragment>
					);
				})}
			</div>
			<div className="heatFoot">
				<span aria-live="polite">
					{picked ? description(picked) : counts.size + " active days · UTC"}
				</span>
				<span className="legend">
					0{" "}
					{[0, 1, 2, 3, 4].map((n) => (
						<i key={n} data-level={n} />
					))}{" "}
					4+
				</span>
			</div>
			</>}
            {!lc && !cf && <details>
				<summary>How are solves counted?</summary>
				<p>
					One latest dated solve per problem across your LeetCode log and linked
					Codeforces history. New manual sheet marks fill gaps. Older undated
					marks, lessons and failed submissions are excluded. LeetCode imports
					only the latest 20 accepts per sync.
				</p>
			</details>}
		</section>
	);
}
