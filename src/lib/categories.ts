export const categories = [
  { slug: 'nail-art', name: 'Nail Art', blurb: 'Easy nail designs, manicure tips and polish ideas you can do at home.', image: '/images/nail-art.jpg' },
  { slug: 'hairstyles', name: 'Hairstyles', blurb: 'Everyday hairstyles, braids, buns and hair care for every hair type.', image: '/images/hairstyles.jpg' },
  { slug: 'mehndi-designs', name: 'Mehndi Designs', blurb: 'Beautiful henna patterns for hands and feet, from simple to bridal.', image: '/images/mehndi.jpg' },
  { slug: 'earrings-jewelry', name: 'Earrings & Jewelry', blurb: 'Elegant earrings and jewelry ideas, from everyday gold to bridal sparkle.', image: '/images/earrings-jewelry.webp' },
];

export function getCategory(slug) {
  return categories.find((c) => c.slug === slug);
}
