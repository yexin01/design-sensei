export default function SignupForm({ register, fieldId }) {
  return (
    <form>
      <label htmlFor="email">Email</label>
      <input id="email" type="email" className="text-base md:text-sm focus:outline-none focus-visible:ring-2" />
      <label>
        Name
        <input type="text" />
      </label>
      <label htmlFor={fieldId}>Company</label>
      <input id={fieldId} />
      <input type="hidden" name="token" />
      <input type="search" aria-label="Search the archive" />
      <input {...register("plan")} />
      <input type="submit" value="Sign up" />
      <a href="/terms"><Trans id="terms" /></a>
      <button type="submit">{"Continue"}</button>
    </form>
  );
}
