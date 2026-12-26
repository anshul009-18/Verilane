const api = process.env.API_URL || "http://127.0.0.1:8000";
export default { rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }] };
