import React, { useEffect, useState } from "react";

const DAY = 86400000;
const short = (d) => d.toISOString().slice(0, 10);
function columns() {
	return innerWidth < 560 ? 14 : innerWidth < 960 ? 26 : 53;
}

export default function Heatmap({ dates }) {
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
	for (const d of dates)
		if (d >= lower && d <= upper) counts.set(d, (counts.get(d) || 0) + 1);
	const start =
		today - (((now.getUTCDay() + 6) % 7) + 7 * (weeks - 1 + back)) * DAY;
	const cells = Array.from(
		{ length: weeks * 7 },
		(_, i) => new Date(start + i * DAY),
	);
	const number = (d) => counts.get(d) || 0;
	const description = (d) =>
		d + " · " + number(d) + (number(d) === 1 ? " solve" : " solves");
	const total = [...counts.values()].reduce((a, b) => a + b, 0);
	function move(step) {
		page(Math.max(0, Math.min(53 - weeks, back + step)));
		inspect("");
	}
	return (
		<section className="heat" aria-label="Solve calendar">
			<div className="heatTop">
				<h3>
					{total} {total === 1 ? "problem" : "problems"} solved{" "}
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
			<details>
				<summary>How are solves counted?</summary>
				<p>
					One latest dated solve per problem across your LeetCode log and linked
					Codeforces history. New manual sheet marks fill gaps. Older undated
					marks, lessons and failed submissions are excluded. LeetCode imports
					only the latest 20 accepts per sync.
				</p>
			</details>
		</section>
	);
}
