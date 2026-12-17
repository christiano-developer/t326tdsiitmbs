// Count the even numbers in ?nums=. Change the key and the filter to your assigned operation.
const CODE = "TDS-XXXXXX"; // your code from the exam page
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Access-Control-Allow-Headers": "*",
};

export default {
  async fetch(request) {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    const raw = new URL(request.url).searchParams.get("nums") ?? "";
    const nums = raw.split(",").map((s) => s.trim()).filter(Boolean).map(Number);
    const count_even = nums.filter((n) => Number.isInteger(n) && n % 2 === 0).length;
    return Response.json({ code: CODE, count_even }, { headers: { ...CORS, "Cache-Control": "no-store" } });
  },
};
