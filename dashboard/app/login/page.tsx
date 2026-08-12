import { cookies } from "next/headers";
import { redirect } from "next/navigation";

export default async function Login({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const params = await searchParams;

  async function login(formData: FormData) {
    "use server";
    const token = String(formData.get("token") ?? "");
    if (token && token === (process.env.DASHBOARD_TOKEN || "change-me")) {
      (await cookies()).set("dash_token", token, {
        httpOnly: true,
        sameSite: "lax",
        maxAge: 60 * 60 * 24 * 30,
        path: "/",
      });
      redirect("/calls");
    }
    redirect("/login?error=1");
  }

  return (
    <div className="mx-auto mt-24 max-w-sm rounded-lg border border-neutral-200 bg-white p-6 shadow-sm">
      <h1 className="text-lg font-semibold">Dashboard access</h1>
      <p className="mt-1 text-sm text-neutral-500">
        Enter the dashboard token (DASHBOARD_TOKEN in .env).
      </p>
      {params.error ? (
        <p className="mt-2 rounded bg-red-50 px-2 py-1 text-sm text-red-700">Wrong token.</p>
      ) : null}
      <form action={login} className="mt-4 flex flex-col gap-3">
        <input
          type="password"
          name="token"
          placeholder="token"
          className="rounded border border-neutral-300 px-3 py-2 text-sm outline-none focus:border-neutral-500"
          autoFocus
        />
        <button
          type="submit"
          className="rounded bg-neutral-900 px-3 py-2 text-sm font-medium text-white hover:bg-neutral-700"
        >
          Enter
        </button>
      </form>
    </div>
  );
}
