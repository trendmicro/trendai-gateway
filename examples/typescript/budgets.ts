import { TrendAIGateway, formatUsd, nanoFromUsd } from "@trendai/gateway";
import { env } from "./env.js";

const client = new TrendAIGateway();
const projectId = env("AIGW_PROJECT_ID");

const rule = await client.budgetRules.create({
    name: "Support assistant monthly allowance",
    selector: { clauses: [{ kind: "project", ref: projectId }] },
    allocation: { amount: nanoFromUsd(50), every: "month" },
    rollover: { mode: "lapse" },
    alerts: { thresholds: [{ percent: 80 }, { percent: 100 }] },
});
console.log("rule", rule.id, rule.status);

const budgets = client.budgets.list({ filter: { holderId: { eq: projectId } } });
for await (const budget of budgets) {
    console.log(budget.name, budget.holderType, budget.status, budget.enforcement, "spent", formatUsd(budget.figures?.spent ?? "0"));
}
