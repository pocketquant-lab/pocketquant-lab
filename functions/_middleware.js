export async function onRequest(context) {
  const url = new URL(context.request.url);
  const proto = context.request.headers.get("x-forwarded-proto") || url.protocol.replace(":", "");
  if (url.protocol === "http:" || proto === "http") {
    url.protocol = "https:";
    return Response.redirect(url.toString(), 301);
  }
  const path = url.pathname;
  if (path.startsWith("/naver") && path.endsWith(".html")) {
    const filename = path.substring(1);
    return new Response(`naver-site-verification: ${filename}`, {
      status: 200,
      headers: {
        "content-type": "text/html; charset=utf-8",
        "cache-control": "public, max-age=0, must-revalidate"
      }
    });
  }
  return context.next();
}
