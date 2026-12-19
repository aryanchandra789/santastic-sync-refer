import { useEffect, useState } from 'react';
import { fetchPrivateImageObjectUrl } from '../lib/api';

/**
 * Locked Decision D-022 & SECURITY_PRIVACY.md Section 4:
 * - Fetches uploaded wishlist item images with the authenticated Bearer JWT header
 *   so private images obey exact owner / currently-assigned-Santa authorization.
 * - Falls back to an icon displaying the first letter of the item title when no
 *   image is present.
 */
export function PrivateWishlistImage({
  title,
  imageUrl,
  token,
  className = 'w-14 h-14',
}: {
  title: string;
  imageUrl?: string | null;
  token: string;
  className?: string;
}) {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const initial = (title || '?').trim().charAt(0).toUpperCase() || '?';

  useEffect(() => {
    let active = true;
    let createdUrl: string | null = null;

    if (!imageUrl || !token) {
      setObjectUrl(null);
      return;
    }

    fetchPrivateImageObjectUrl(imageUrl, token)
      .then((url) => {
        if (active) {
          createdUrl = url;
          setObjectUrl(url);
        } else {
          URL.revokeObjectURL(url);
        }
      })
      .catch(() => {
        if (active) {
          setObjectUrl(null);
        }
      });

    return () => {
      active = false;
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [imageUrl, token]);

  if (objectUrl) {
    return (
      <img
        src={objectUrl}
        alt={title}
        className={`${className} rounded-xl object-cover border border-[#d5dfe4] shrink-0 bg-white`}
      />
    );
  }

  return (
    <div
      aria-label={`${title} initial icon`}
      className={`${className} rounded-xl bg-[#dfece5] text-[#143324] border border-[#2e5a44]/15 font-heading font-semibold text-xl flex items-center justify-center shrink-0`}
    >
      {initial}
    </div>
  );
}
