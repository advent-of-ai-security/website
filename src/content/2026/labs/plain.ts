export const plain = (text: string) =>
  text
    .replace(/^[ \t]*```[\w-]*[ \t]*(?:\n|$)/gm, '')
    .replace(/(\*\*|__)(?=\S)([^\n]*?\S)\1/g, '$2')
    .replace(/`([^`\n]+)`/g, '$1')
    .trimEnd();
