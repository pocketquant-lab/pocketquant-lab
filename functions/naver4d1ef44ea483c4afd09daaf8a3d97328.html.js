export async function onRequest(context) {
  return new Response("naver-site-verification: naver4d1ef44ea483c4afd09daaf8a3d97328.html", {
    status: 200,
    headers: {
      "content-type": "text/html; charset=utf-8",
      "cache-control": "public, max-age=0, must-revalidate"
    }
  });
}
