const { chromium } = require("playwright-core"),
	assert = require("assert");
(async () => {
	const stress = process.argv.includes("stress");
	const browser = await chromium.launch({ channel: "chrome" });
	try {
		const p = await browser.newPage({
			viewport: { width: 1366, height: 768 },
			deviceScaleFactor: 0.5,
		});
		p.setDefaultTimeout(12000);
		await p.emulateMedia({ reducedMotion: "reduce" });
		const errors = [];
		p.on("pageerror", (e) => errors.push(e.message));
		const now = new Date().toISOString(),
			name = stress ? "a".repeat(50) : "Student";
		const topic = stress ? "a".repeat(60) : "Dynamic Programming";
		const problem = {
			slug: "two-sum",
			title: stress ? "Super".repeat(50) : "Two Sum",
			needed_hint: true,
			stage: 0,
			due: now,
			solved_at: now,
			topic,
		};
		const g = {
			covered: 3,
			total: 5,
			topics: [
				{ tagName: topic, problemsSolved: 4 },
				{ tagName: "Binary Search", problemsSolved: 1 },
			],
		};
		const data = {
			leetcode_activity: { [now.slice(0,10)]: 9 },
            solve_dates: {
				"lc:two-sum": now.slice(0, 10),
				"lc:valid-parentheses": now.slice(0, 10),
			},
			problems: [
				problem,
				{ ...problem, slug: "valid-parentheses", title: "Valid Parentheses" },
			],
			insights: {
				updated: now,
				solved: {
					solvedProblem: 1350,
					easySolved: 350,
					mediumSolved: 900,
					hardSolved: 100,
				},
				groups: { fundamental: g, intermediate: g, advanced: g },
				activity: {
					current: 35,
					today: true,
					week: Array.from({ length: 7 }, (_, i) => ({
						date: "2026-12-2" + i,
						active: i !== 3,
					})),
				},
				plan: Array.from({ length: 4 }, () => ({
					title: "Practice " + topic,
					reason: "You needed help with three problems this week.",
				})),
			},
			due_now: ["two-sum"],
			weak_topics: [{ topic, hints: 2, rated: 5 }],
			ratings: {},
			intervals: [1, 3, 7],
		};
		await p.route("**/*", (route) => {
			const path = new URL(route.request().url()).pathname;
			if (path === "/" || path.startsWith("/static/"))
				return route.fulfill({
					path: path === "/" ? "static/index.html" : path.slice(1),
				});
			const cf = route.request().url().endsWith("codeforces");
			const r = {
				"/login": { access_token: "demo" },
				"/preview": { topics: ["Array", "Graph"] },
				"/me": {
					login: name,
					leetcode: name,
					pilot: true,
					codeforces: {
						handle: name,
						submissions: 100,
						solved: 25,
						synced_at: now,
					},
					status: "Up to date.",
					next_sync: now,
				},
				"/practice": data,
				"/recommendations": {
					problems: [
						{
							id: cf ? "cf:4:A" : "lc:test",
							topic,
							title: cf ? "Watermelon" : "Longest Increasing Subsequence",
							reason: "A practice problem",
							url: "#",
						},
						{
							id: "test",
							topic,
							title: "A practice problem",
							reason: "Try this next.",
							url: "#",
						},
					],
					alternatives: [],
					notice: "Example",
				},
			};
			return route.fulfill({ json: r[path] || {} });
		});
		const creds = { login: "demo", password: "demoonlytesting" };

		await p.goto("http://localhost/");
		for (const width of [320, 390, 768, 1366]) {
			await p.setViewportSize({ width, height: 850 });
			assert.equal(
				await p.evaluate(() => document.documentElement.scrollWidth),
				width,
			);
			await p.evaluate(() => document.fonts.ready);
			if (process.env.SHOTS)
				await p.screenshot({ path: ".tools/home" + width + ".png" });
		}
		await p.fill("#tryHandle", "Student");
		await p.click(".preview button");
		await p.locator(".preview span").first().waitFor();
		assert.equal(await p.locator(".preview span").count(), 2);
		await p.click(".preview button[type=button]");
		assert.equal(await p.inputValue("#auth [name=leetcode]"), "Student");
		await p.click("#closeAuth");
		await p.locator("#login").click();
		await p.fill("#auth [name=login]", creds.login);
		await p.fill("#auth [name=password]", creds.password);
		await p.setViewportSize({ width: 320, height: 640 });
		await p.click("#toggle");
		await p.click("#toggle");
		assert(
			await p
				.locator("#access")
				.evaluate((el) => el.scrollWidth <= el.clientWidth),
		);
		await p.click("#submitAuth");
		await p.locator(".queue .pickrow a").first().waitFor();
		await p.evaluate(() => document.fonts.ready);
		assert.equal(await p.locator(".daily .trend circle:visible").count(), 7);
		assert.match(
			await p.locator(".daily .trend svg").getAttribute("aria-label"),
			/ 2$/,
		);
		await p.evaluate(() =>
			document
				.querySelectorAll("#tracker details")
				.forEach((d) => (d.open = true)),
		);
		for (const width of [
			1440, 1366, 1280, 1024, 900, 820, 768, 430, 390, 375, 360, 320,
		]) {
			await p.setViewportSize({ width, height: width > 900 ? 768 : 844 });
			if (process.env.SHOTS && [390, 1366].includes(width))
				await p.screenshot({ path: ".tools/log" + width + ".png" });
			assert(
				await p.evaluate(() => {
					const a = document
						.querySelector(".tasks article")
						.getBoundingClientRect();
					const b = document
						.querySelector(".daily .trend")
						.getBoundingClientRect();
					return a.right <= b.left || a.bottom <= b.top || b.bottom <= a.top;
				}),
				"Review and chart overlap at " + width,
			);
			const check = () =>
				p.evaluate(() => [
					document.documentElement.scrollWidth,
					...[
						...document.querySelectorAll(
							"#tracker *,dialog[open],dialog[open] *",
						),
					]
						.filter(
							(e) =>
								e.clientWidth &&
								e.scrollWidth > e.clientWidth + 2 &&
								!e.matches("input,textarea,select"),
						)
						.map((e) => [
							e.id || e.className || e.tagName,
							e.scrollWidth - e.clientWidth,
						])
						.slice(0, 10),
				]);
			assert.deepStrictEqual(
				await check(),
				[width],
				"Dashboard overflow at " + width,
			);
			assert.equal(
				await p.locator('.heat [data-level="2"][aria-label]').count(),
				1,
			);
			await p.locator(".sources button").nth(1).click();
            assert.match(await p.locator(".heat h3").innerText(), /9 submissions/);
            assert.equal(await p.locator('.heat [aria-label$="9 submissions"]').count(),1);
            await p.locator(".sources button").nth(2).click();
            assert.deepStrictEqual(await check(),[width]);
            await p.locator(".sources button").first().click();
            if (width === 390) {
				await p.getByRole("button", { name: "Earlier weeks" }).click();
				assert.equal(
					await p.locator('.heat [data-level="2"][aria-label]').count(),
					0,
				);
				await p.getByRole("button", { name: "Later weeks" }).click();
				await p.locator('.heat [data-level="2"][aria-label]').click();
				assert.match(await p.locator(".heatFoot").innerText(), /2 solves/);
			}
			await p.locator(".paths .cp button").first().click();
			await p.locator(".library.cp").waitFor();
			assert.equal(
				await p.locator(".library progress").getAttribute("max"),
				"372",
			);
			await p.locator(".sections button").first().click();
			await p.locator(".paths .az button").first().click();
			await p.locator(".library.az").waitFor();
			assert.equal(
				await p.locator(".library progress").getAttribute("max"),
				"453",
			);
			await p.locator(".library input").fill("Two Sum");
			assert.equal(
				await p
					.locator(".library .pickrow")
					.filter({
						has: p.getByRole("heading", { name: "Two Sum", exact: true }),
					})
					.locator(".judges a")
					.count(),
				2,
			);
			await p.getByRole("button", { name: "Lessons", exact: true }).click();
			assert.equal(
				await p.locator(".library progress").getAttribute("max"),
				"41",
			);
			for (const label of [
				"CP-31",
				"Striver A2Z",
				"Account",
				"Reviews",
				"Progress",
			]) {
				await p
					.locator(label === "Account" ? "#accountNav" : ".sections")
					.getByRole("button", { name: label, exact: true })
					.click();
				if (label === "Progress") {
					await p.locator("#history svg").waitFor();
					assert.equal(await p.locator("#history circle:visible").count(), 7);
					assert.match(
						await p.locator("#history svg").getAttribute("aria-label"),
						/ 2$/,
					);
				}
				if (process.env.SHOTS && [390, 1366].includes(width))
					await p.screenshot({ path: ".tools/" + label + width + ".png" });
				if (label === "CP-31") {
					await p.locator(".library .pickrow a").first().waitFor();
					await p.locator(".cp .filters select").first().selectOption("800");
					assert.equal(
						await p.locator(".library progress").getAttribute("max"),
						"31",
					);
					await p.locator(".library input").fill("Halloumi");
					await p.locator(".library .pickrow summary").click();
					assert.equal(
						await p.locator(".library .pickrow details .judges a").count(),
						2,
					);
					assert.equal(await p.locator(".library .pickrow").count(), 1);
				}
				assert.deepStrictEqual(
					await check(),
					[width],
					label + " overflow " + width + JSON.stringify(await check()),
				);
			}
			const issues = await p.evaluate(() => {
				const all = [...document.querySelectorAll("#stats .card")];
				const invalid = all.filter(
					(el) => el.getBoundingClientRect().width < 200,
				);
				const rows = new Set(
					[...document.querySelectorAll("#week span")].map((e) => e.offsetTop),
				);
				const colors = [...document.querySelectorAll("#stats .card")]
					.filter(
						(el) =>
							getComputedStyle(el).backgroundColor !== "rgb(255, 255, 255)",
					)
					.map((el) => el.className);
				return [invalid.length, rows.size > 1, colors.slice(0, 6)];
			});
			assert.deepStrictEqual(
				issues,
				[0, false, []],
				"Window, streak or color regression " + width + JSON.stringify(issues),
			);
			await p.locator(".sections button").first().click();
			await p.locator("#add").click();
			assert.deepStrictEqual(
				await check(),
				[width],
				"Dialog overflow at " + width,
			);
			console.log(width, "OK");
			await p.click("#cancel");
			await p.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
		}
		{
			await p.getByRole("button", { name: "Reviews", exact: true }).click();
			await p.locator("#filter").click();
			await p.locator("#list button").first().click();
			assert(
				await p
					.locator("#editor")
					.evaluate((el) => el.scrollWidth <= el.clientWidth),
			);
			await p.click("#cancel");
			await p.click("#logout");
			await p.locator("#welcome").waitFor();
			await p.locator(".sheetLinks .cp").click();
			await p.fill("#auth [name=login]", creds.login);
			await p.fill("#auth [name=password]", creds.password);
			await p.click("#submitAuth");
			await p.locator(".library.cp .pickrow").first().waitFor();
		}
		assert.deepStrictEqual(errors, []);
	} finally {
		await browser.close();
	}
})().catch((e) => {
	console.error(e);
	process.exit(1);
});
