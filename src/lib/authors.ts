// The site's author. Every article byline links to her profile page.
// Single-author site: the article template and listing cards read from here,
// so a name/photo/bio change updates every article automatically.
export const author = {
  name: 'Maya Ellison',
  slug: 'maya-ellison',
  url: '/author/maya-ellison/',
  absoluteUrl: 'https://coutureblush.com/author/maya-ellison/',
  role: 'Beauty Editor & Writer',
  photo: '/images/author/maya-ellison.webp',
  photoAlt: 'Maya Ellison, beauty editor at CoutureBlush',
  shortBio:
    'Maya is the beauty editor at CoutureBlush, writing about nail art, hairstyles, mehndi and jewelry — ideas you can actually try at home.',
  bio: [
    'Maya Ellison is the beauty editor and writer behind CoutureBlush. She spends her days testing nail colours, braiding hair, sketching mehndi patterns and hunting for earrings that stay comfortable long past dinner.',
    'Her work covers the whole beauty shelf — nail art, hairstyles, mehndi and henna, earrings and jewelry, and bridal beauty — always with honest, try-it-yourself advice and photos that show the real thing. When she is not writing, she is usually at her vanity trying the next design before it ever reaches the blog.',
  ],
  interests: [
    { name: 'Nail Art', url: '/category/nail-art/' },
    { name: 'Hairstyles', url: '/category/hairstyles/' },
    { name: 'Mehndi & Henna', url: '/category/mehndi-designs/' },
    { name: 'Earrings & Jewelry', url: '/category/earrings-jewelry/' },
    { name: 'Bridal Beauty', url: '/blog/' },
  ],
};
