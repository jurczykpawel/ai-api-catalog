/** Languages, sources and lengths of the blog; the build runs it first. */
import { blogProblems, blogWarnings, contentDir } from '../blog-validation.mjs';

const problems = blogProblems(contentDir);
if (problems.length) {
  console.error(`Blog check failed (${problems.length}):\n- ${problems.join('\n- ')}`);
  process.exit(1);
}
for (const warning of blogWarnings(contentDir)) console.warn(`Warning: ${warning}`);
console.log('Blog check passed.');
