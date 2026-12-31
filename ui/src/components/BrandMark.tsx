export function BrandMark({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#0f6a5b" />
      <path d="M11.5 9.5h5a3.1 3.1 0 0 1 0 6.2h-5zM11.5 15.7h6a3.4 3.4 0 0 1 0 6.8h-6z" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
