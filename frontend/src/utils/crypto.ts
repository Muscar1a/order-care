/**
 * Tiện ích băm mật khẩu tại Client bằng Web Crypto API (W3C Standard)
 * Đảm bảo mật khẩu dạng văn bản thô (plaintext) không bao giờ truyền qua mạng.
 */

export async function hashPasswordForTransit(password: string): Promise<string> {
  const encoder = new TextEncoder();
  const data = encoder.encode(`order_care_auth_v1:${password}`);
  const hashBuffer = await window.crypto.subtle.digest('SHA-256', data);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((b) => b.toString(16).padStart(2, '0')).join('');
}
