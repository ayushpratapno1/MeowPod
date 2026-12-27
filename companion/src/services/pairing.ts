// Only the versioned MeowPod payload is accepted from the scanner.
export function parsePairing(value:string, scanned:boolean) {
  const prefix='MEOWPOD:1:';
  if (value.length>110 || (scanned && !value.startsWith(prefix))) return null;
  const code=scanned ? value.slice(prefix.length) : value.trim();
  const match=/^([0-9.]{7,15})\/[A-Za-z0-9_-]{43}\/[A-Za-z0-9_-]{32}$/.exec(code);
  if (!match || match[0]!==code) return null;
  const ip=match[1];
  const octets=ip.split('.').map(Number);
  if (octets.length!==4 || octets.join('.')!==ip || octets.some(n=>n>255)) return null;
  const [a,b]=octets;
  if (!(a===10 || (a===172 && b>=16 && b<=31) || (a===192 && b===168))) return null;
  return {ip,code};
}
