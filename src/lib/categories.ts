export const categories = [
  { slug: 'nail-art', name: 'Nail Art', blurb: 'Easy nail designs, manicure tips and polish ideas you can do at home.', image: '/images/nail-art.jpg' },
  { slug: 'hairstyles', name: 'Hairstyles', blurb: 'Everyday hairstyles, braids, buns and hair care for every hair type.', image: '/images/hairstyles.jpg' },
  { slug: 'mehndi-designs', name: 'Mehndi Designs', blurb: 'Beautiful henna patterns for hands and feet, from simple to bridal.', image: '/images/mehndi.jpg' },
  { slug: 'colors', name: 'Colors', blurb: 'Colour palettes, shade guides and colour combinations for fashion and beauty.', image: '/images/colors.jpg' },
  { slug: 'trends', name: 'Trends', blurb: 'What is new in fashion and beauty right now, explained simply.', image: '/images/trends.jpg' },
  { slug: 'makeup', name: 'Makeup', blurb: 'Makeup looks, techniques and product guides for beginners and beyond.', image: '/images/makeup.webp' },
  { slug: 'skincare', name: 'Skincare', blurb: 'Simple skincare routines, skin care tips and honest product guidance.', image: '/images/skincare.jpg' },
];

export function getCategory(slug) {
  return categories.find((c) => c.slug === slug);
}
