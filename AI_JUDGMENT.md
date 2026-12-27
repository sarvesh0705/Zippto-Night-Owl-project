# AI judgment
**Where AI helped:** profiling the raw files, writing the cleaning SQL, the 12 queries, the experiment tests, the dashboard and the memo draft.

**How it was checked:** row counts before and after each step; no duplicate pair still disagrees on time, city or GMV; no refund is left without an order.

**Where it was wrong:** the first city mapping ignored trailing spaces ("bengaluru ", "hyderabad "). About ₹57.9 lakh of net GMV fell into a blank city, and Hyderabad's night margin showed -₹69.62 instead of -₹52.14. A blank row in the city table exposed it; trimming the text fixed it.

**Add your own check here before submitting** (for example, recompute Q3 and Q11 by hand).
