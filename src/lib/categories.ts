export const categories = [
  { slug: 'nail-art', name: 'Nail Art', blurb: 'Easy nail designs, manicure tips and polish ideas you can do at home — French tips, nude shades, black and gold, minimal details. Browse the collection.', image: '/images/nail-art.webp' },
  { slug: 'hairstyles', name: 'Hairstyles', blurb: 'Everyday hairstyles, braids, buns and hair care for every hair type — styles for short, medium and long hair you can do at home. Browse the collection.', image: '/images/hairstyles.webp' },
  { slug: 'mehndi-designs', name: 'Mehndi Designs', blurb: 'Beautiful henna patterns for hands and feet, from simple to bridal — traditional paisley, Arabic vines and modern back-hand designs. Browse the collection.', image: '/images/mehndi.webp' },
  { slug: 'earrings-jewelry', name: 'Earrings & Jewelry', blurb: 'Elegant earrings and jewelry ideas, from everyday gold to bridal sparkle — studs, hoops, jhumkas and necklaces for every occasion. Browse the collection.', image: '/images/earrings-jewelry.webp' },
];

export function getCategory(slug) {
  return categories.find((c) => c.slug === slug);
}
