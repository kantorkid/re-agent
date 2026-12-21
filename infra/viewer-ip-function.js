// CloudFront Function (cloudfront-js-2.0), viewer request, behavior /agent*.
// Overwrites x-viewer-ip with the IP CloudFront saw, so a viewer-sent value never survives.
function handler(event) {
  var req = event.request;
  req.headers['x-viewer-ip'] = { value: event.viewer.ip };
  return req;
}
