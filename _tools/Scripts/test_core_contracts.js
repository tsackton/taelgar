// Exercise the maintained Core modules against vault-owned cases, without a live vault.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");

const checkout = process.env.TAELGARVERSE_CORE;
const core = file => import(pathToFileURL(path.resolve(checkout, file)).href);

if (checkout) {
    test("Core renders the same Obsidian destinations checked by Python", async () => {
        const file = "tests/fixtures/obsidian-links.json";
        const fixture = require("./" + file);
        assert.deepEqual(JSON.parse(fs.readFileSync(path.join(checkout, file), "utf8")), fixture);
        const {ContentStore} = await core("src/content-store.mjs");
        const {authoredEntry} = await core("src/authored-links.mjs");
        const {indexImageEntry} = await core("src/index-images.mjs");
        const store = new ContentStore(fixture.files.map(id => ({
            id, target:id, name:path.posix.basename(id, ".md"), extension:path.posix.extname(id),
            ...(id.endsWith(".md") && {slug:id.slice(0,-3), note:{metadata:{aliases:fixture.aliases[id]}}}),
        })));
        for (const [style, raw, expected] of fixture.cases) {
            const target = raw.split(/[|#]/)[0];
            const entry = style === "image" ? indexImageEntry(store, raw, fixture.source)
                : authoredEntry(store, style === "markdown" ? decodeURIComponent(target) : target, fixture.source);
            assert.equal(entry?.id ?? null, expected, style + " " + raw);
        }
    });

    test("the Core campaign reader agrees with the vault on registry and directory validity", async () => {
        const {parseCampaignIndex, campaignRegistry} = await core("src/campaign-registry.mjs");
        for (const sample of require("./tests/fixtures/campaign-registry.json")) {
            const notes = new Map([["One.md", {name: "One", ...sample.one}], ["Two.md", {name: "Two", ...sample.two}]]);
            const read = () => campaignRegistry(parseCampaignIndex(sample.raw), path => notes.get(path));
            if (sample.valid) assert.deepEqual(Object.keys(read().campaigns), ["one", "two"], sample.name);
            else assert.throws(read, Error, sample.name);
        }
    });

    test("Core and vault use the same map cases and agree on authored locations", async () => {
        const {readMapRecord, selectWorldLocation} = await core("src/map-locator-record.mjs");
        const file = "tests/fixtures/map-locator-records.json";
        const cases = require("./" + file);
        assert.deepEqual(JSON.parse(fs.readFileSync(path.join(checkout, file), "utf8")), cases);
        for (const sample of cases) {
            const record = readMapRecord(sample.source);
            assert.equal(record?.version, sample.version, sample.name);
            assert.deepEqual(selectWorldLocation(record)?.locator, sample.worldLocator, sample.name);
        }
    });

    test("Core applies the DR calendar and the same before-state cutoffs as lint", async () => {
        const {filterComments} = await core("src/comments.mjs");
        for (const {value, cutoff} of require("./tests/fixtures/date-blocks.json")) {
            for (const suffix of ["", "b", "a"]) {
                const marker = "%%^Date:" + value + suffix + "%%visible%%^End%%";
                const render = () => filterComments(marker, {date: cutoff ?? "1721-01-01"});
                if (!cutoff || suffix === "a") assert.throws(render, {status: 422}, marker);
                else assert.equal(render(), suffix === "b" ? "" : "visible", marker);
            }
        }
    });

    test("publication rejects the same unsupported spoiler forms as Git and AI Review", async () => {
        const {stripWebsiteSecrets} = await core("src/website-secrets.mjs");
        for (const sample of require("./tests/fixtures/spoiler-placeholders.json")) {
            const strip = () => stripWebsiteSecrets(sample.source, "Example.md");
            if (sample.reject) assert.throws(strip, error => !error.message.includes("HIDDEN"), sample.name);
            else {
                const expected = sample.clean.replace(/%%SECRET\[v2:[a-f0-9]{32}\]%%|^[ \t]*###secret\[v2:[a-f0-9]{32}\]/gm, "");
                assert.equal(strip(), expected, sample.name);
            }
        }
    });
}
